# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso del Pronto Soccorso.

Regole applicate qui:

- accettazione rapida idempotente, numerazione ``PS-AAAA-NNNNNN`` per anno;
- paziente anonimo = cartella provvisoria, con codice ``SCON-`` tracciato;
- macchina a stati di docs/03 §2 con permessi per singola transizione;
- triage/ritriage immutabili, suggerimento mai applicato in automatico,
  deroga motivata;
- guardie: consulenza richiesta/risolta, sala OBI obbligatoria, proposta di
  ricovero con reparto, chiusura solo dal verbale;
- proiezione dello stato paziente e audit su ogni evento.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from statistics import mean, median
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Admission,
    Encounter,
    ErAccess,
    ErAssignment,
    ErClosure,
    ErConsultation,
    ErFamilyCommunication,
    ErMedicationAdmin,
    ErNote,
    ErProcedure,
    ErStateTransition,
    ErTriage,
    Observation,
    Patient,
    PatientStatus,
    PatientStatusHistory,
    Room,
    TriageCode,
    TriageRule,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.adt import parse_datetime, validate_vitals
from opencare.domain.clinical_extras import normalize_appointments, normalize_drugs
from opencare.domain.er import (
    TriageRuleSpec,
    TriageSuggestion,
    check_er_transition,
    closure_state,
    is_overdue,
    is_terminal,
    minutes_between,
    overcrowding_level,
    suggest_code,
    ticket_due_for,
    validate_closure,
    validate_triage_assignment,
)
from opencare.repositories.er import ErRepository
from opencare.repositories.patients import PatientRepository
from opencare.services.audit import AuditService
from opencare.services.patients import PatientService
from opencare.services.report_mirror import ReportMirror

TRIAGE_VITALS = {
    "systolic_bp",
    "diastolic_bp",
    "heart_rate",
    "respiratory_rate",
    "spo2",
    "temperature",
    "glucose",
    "pain_nrs",
    "gcs_total",
}


@dataclass(frozen=True)
class ErAccessDetail:
    access: ErAccess
    patient: Patient
    encounter: Encounter
    triages: list[ErTriage] = field(default_factory=list)
    transitions: list[ErStateTransition] = field(default_factory=list)
    closure: ErClosure | None = None
    room: Room | None = None


@dataclass(frozen=True)
class BoardAccess:
    access: ErAccess
    patient: Patient
    color: str | None
    room_code: str | None
    clinician_name: str | None
    door_to_triage_minutes: int | None
    waiting_minutes: int | None
    total_minutes: int
    overdue: bool


@dataclass(frozen=True)
class ErBoard:
    generated_at: datetime
    accesses: list[BoardAccess]
    rooms: list[dict]
    counts_by_color: dict[str, int]
    waiting_count: int
    boarding_count: int


class ErService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = ErRepository(session)
        self.patients = PatientRepository(session)
        self.audit = AuditService(session)

    # -- accettazione -----------------------------------------------------
    async def create_access(
        self,
        *,
        actor: Actor,
        data: Mapping[str, Any],
        idempotency_key: str | None = None,
    ) -> tuple[ErAccessDetail, bool]:
        if idempotency_key:
            existing = await self.repo.get_by_idempotency(idempotency_key)
            if existing is not None:
                detail = await self._detail(existing)
                return detail, True

        patient = await self._resolve_patient(actor=actor, data=data)
        department = await self.repo.er_department()
        if department is None:
            raise AppError(500, "er.department_missing")

        arrival_mode = str(data.get("arrival_mode") or "WALK_IN").upper()
        if arrival_mode not in enums.ER_ARRIVAL_MODES:
            raise AppError(422, "er.arrival_mode_invalid", {"arrival_mode": arrival_mode})

        now = utcnow()
        encounter = Encounter(
            patient_id=patient.id,
            type="ER",
            status="OPEN",
            department_id=department.id,
            started_at=now,
            created_by=actor.user_id or "",
        )
        self.session.add(encounter)
        await self.session.flush()

        year = now.year
        number = await self.patients.next_number("ER_ACCESS", year, "PS")
        access = ErAccess(
            encounter_id=encounter.id,
            patient_id=patient.id,
            access_number=f"PS-{year}-{number:06d}",
            arrival_mode=arrival_mode,
            state="REGISTERED",
            is_anonymous=bool(patient.is_provisional),
            provisional_patient_code=patient.provisional_code,
            registered_at=now,
            source=str(data.get("source") or "ONLINE").upper(),
            client_created_at=parse_datetime(data["client_created_at"])
            if data.get("client_created_at")
            else None,
            idempotency_key=idempotency_key,
            created_by=actor.user_id or "",
        )
        access.chief_complaint_enc = _text(data.get("chief_complaint"))
        access.arrival_notes_enc = _text(data.get("arrival_notes"))
        access.referral_source = _text(data.get("referral_source"))
        await self.repo.add_access(access)
        await self.repo.add_transition(
            ErStateTransition(
                er_access_id=access.id,
                from_state=None,
                to_state="REGISTERED",
                reason="accettazione",
                actor_id=actor.user_id,
                actor_role=actor.role,
                occurred_at=now,
                duration_seconds=None,
            )
        )
        await self._project_status(
            patient_id=patient.id,
            location="IN_ER",
            condition="STABLE",
            encounter_id=encounter.id,
            department_id=department.id,
            source_event="er.access_created",
            actor=actor,
        )
        await self.audit.record(
            action="er.access_created",
            entity="er_access",
            entity_id=access.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{access.access_number} mode={arrival_mode}",
        )
        await self.session.commit()
        return await self._detail(access), False

    async def create_anonymous_access(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> tuple[ErAccessDetail, bool]:
        patients = PatientService(self.session, self.settings)
        patient = await patients.create_provisional(
            actor=actor,
            data={
                "sex": data.get("sex") or "U",
                "phone": data.get("phone"),
                "address": data.get("address"),
            },
        )
        return await self.create_access(
            actor=actor,
            data={**data, "patient_id": patient.id},
            idempotency_key=data.get("idempotency_key"),
        )

    async def list_accesses(self, **filters: Any) -> list[dict]:
        return await self.repo.access_rows(**filters)

    async def detail(self, *, actor: Actor, access_id: str) -> ErAccessDetail:
        access = await self._access_or_404(access_id)
        detail = await self._detail(access)
        await self.audit.record(
            action="er.access_viewed",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return detail

    async def patch_access(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErAccessDetail:
        access = await self._access_or_404(access_id)
        if access.closed_at is not None:
            raise AppError(409, "er.access_closed")
        if data.get("arrival_mode"):
            arrival_mode = str(data["arrival_mode"]).upper()
            if arrival_mode not in enums.ER_ARRIVAL_MODES:
                raise AppError(422, "er.arrival_mode_invalid", {"arrival_mode": arrival_mode})
            access.arrival_mode = arrival_mode
        if "referral_source" in data:
            access.referral_source = _text(data.get("referral_source"))
        if "arrival_notes" in data:
            access.arrival_notes_enc = _text(data.get("arrival_notes"))
        if "chief_complaint" in data:
            access.chief_complaint_enc = _text(data.get("chief_complaint"))
        access.state_version += 1
        await self.session.flush()
        await self.audit.record(
            action="er.access_updated",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=",".join(sorted(data)),
        )
        await self.session.commit()
        return await self._detail(access)

    # -- triage -----------------------------------------------------------
    async def suggest(self, *, access_id: str, data: Mapping[str, Any]) -> TriageSuggestion:
        access = await self._access_or_404(access_id)
        patient = await self._patient(access.patient_id)
        return await self._suggest(patient, data)

    async def triage(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErTriage:
        access = await self._access_or_404(access_id)
        if access.state != "WAITING_TRIAGE":
            raise AppError(409, "er.triage_wrong_state", {"state": access.state})
        return await self._record_triage(actor=actor, access=access, data=data, retriage=False)

    async def retriage(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErTriage:
        access = await self._access_or_404(access_id)
        if is_terminal(access.state):
            raise AppError(409, "er.access_closed")
        if await self.repo.count_triages(access.id) == 0:
            raise AppError(409, "er.retriage_without_triage")
        return await self._record_triage(actor=actor, access=access, data=data, retriage=True)

    async def triage_history(self, access_id: str) -> list[ErTriage]:
        access = await self._access_or_404(access_id)
        return await self.repo.triages(access.id)

    async def state_history(self, access_id: str) -> list[ErStateTransition]:
        access = await self._access_or_404(access_id)
        return await self.repo.transitions(access.id)

    # -- transizioni ------------------------------------------------------
    async def transition(
        self,
        *,
        actor: Actor,
        access_id: str,
        data: Mapping[str, Any],
        permissions: set[str],
    ) -> ErAccessDetail:
        access = await self._access_or_404(access_id)
        target = str(data.get("to_state") or "").upper()
        if access.closed_at is not None:
            raise AppError(409, "er.access_closed")
        if target in enums.ER_CLOSURE_OUTCOMES:
            raise AppError(409, "er.use_closure_endpoint", {"outcome": target})

        reason = _text(data.get("reason"))
        check_er_transition(
            access.state,
            target,
            permissions=permissions,
            reason=reason,
        )
        forced = False
        rectify = {
            ("DECEASED", "IN_TREATMENT"),
            ("LEFT_BEFORE_VISIT", "WAITING_TRIAGE"),
        }
        if (access.state, target) in rectify:
            forced = True
            await self._reopen(access)

        if target == "IN_VISIT":
            clinician_id = str(data.get("clinician_id") or "").strip() or actor.user_id
            if access.current_triage_code is None:
                raise AppError(409, "er.triage_required")
            access.current_clinician_id = clinician_id
            if access.visit_started_at is None:
                access.visit_started_at = utcnow()
        elif target == "IN_TREATMENT" and access.state == "IN_VISIT":
            if not await self.repo.medications(access.id) and not await self.repo.procedures(
                access.id
            ):
                raise AppError(409, "er.treatment_record_required")
        elif target == "WAITING_CONSULT":
            if not await self.repo.consultations(access.id):
                raise AppError(409, "er.consultation_required")
        elif target in ("IN_VISIT", "IN_TREATMENT") and access.state == "WAITING_CONSULT":
            consultations = await self.repo.consultations(access.id)
            if any(item.status != "ANSWERED" for item in consultations):
                raise AppError(409, "er.consultation_pending")
        elif target == "IN_OBSERVATION":
            if access.current_room_id is None:
                raise AppError(409, "er.obi_room_required")
            room = await self.repo.get_room(access.current_room_id)
            if room is None or room.kind != "OBI":
                raise AppError(409, "er.obi_room_required")
        elif target == "WAITING_ADMISSION":
            department_id = str(data.get("proposed_department_id") or "").strip()
            if not department_id:
                raise AppError(422, "er.proposed_department_required")
            department = await self.repo.get_department(department_id)
            if department is None or not department.active:
                raise AppError(404, "adt.department_not_found")
            access.proposed_department_id = department.id
        elif target == "WAITING_EXAMS":
            if len((reason or "").strip()) < 5:
                raise AppError(422, "er.exam_reason_required", {"min_length": 5})
        elif target == "ADMITTED":
            await self._link_admission(access, data)

        now = utcnow()
        await self._record_transition(
            access,
            target,
            actor=actor,
            reason=reason or f"transizione a {target}",
            forced=forced,
            now=now,
        )
        if is_terminal(target):
            access.closed_at = now
        access.state = target
        access.state_version += 1
        await self._sync_patient_location(access, actor=actor, event=f"er.state.{target}")
        await self.audit.record(
            action="er.state_rectified" if forced else "er.state_changed",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=f"{target}: {reason or ''}"[:300],
        )
        await self.session.commit()
        return await self._detail(access)

    # -- assegnazione e cartella -----------------------------------------
    async def assign(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErAccessDetail:
        access = await self._access_or_404(access_id)
        if access.closed_at is not None:
            raise AppError(409, "er.access_closed")
        room_id = str(data.get("room_id") or "").strip()
        room = await self.repo.get_room(room_id)
        if room is None:
            raise AppError(404, "adt.room_not_found", {"id": room_id})
        department = await self.repo.get_department(room.department_id)
        if department is None or not department.is_er:
            raise AppError(409, "er.room_not_in_er")
        now = utcnow()
        current = await self.repo.open_assignment(access.id)
        if current is not None:
            current.to_at = now
        access.current_room_id = room.id
        if data.get("clinician_id"):
            access.current_clinician_id = str(data["clinician_id"])
        elif access.current_clinician_id is None:
            access.current_clinician_id = actor.user_id
        await self.repo.add_assignment(
            ErAssignment(
                er_access_id=access.id,
                room_id=room.id,
                clinician_id=access.current_clinician_id,
                from_at=now,
                assigned_by=actor.user_id,
            )
        )
        access.state_version += 1
        await self._project_status(
            patient_id=access.patient_id,
            location="IN_ER",
            condition=self._condition_for(access.current_triage_code),
            encounter_id=access.encounter_id,
            department_id=department.id,
            room_id=room.id,
            source_event="er.room_assigned",
            actor=actor,
        )
        await self.audit.record(
            action="er.room_assigned",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=room.code,
        )
        await self.session.commit()
        return await self._detail(access)

    async def add_note(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErNote:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        note_type = str(data.get("note_type") or "MEDICAL").upper()
        if note_type not in enums.ER_NOTE_TYPES:
            raise AppError(422, "er.note_type_invalid", {"note_type": note_type})
        body = str(data.get("body") or "").strip()
        if len(body) < 3:
            raise AppError(422, "er.note_body_required", {"min_length": 3})
        note = ErNote(
            er_access_id=access.id,
            note_type=note_type,
            recorded_at=utcnow(),
            author_id=actor.user_id or "",
            author_role=actor.role,
        )
        note.body_enc = body
        await self.repo.add_note(note)
        await self.audit.record(
            action="er.note_added",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=note_type,
        )
        await self.session.commit()
        return note

    async def correct_note(
        self, *, actor: Actor, access_id: str, note_id: str, body: str
    ) -> ErNote:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        original = await self.repo.get_note(note_id)
        if original is None or original.er_access_id != access.id:
            raise AppError(404, "er.note_not_found", {"id": note_id})
        if len(body.strip()) < 3:
            raise AppError(422, "er.note_body_required", {"min_length": 3})
        note = ErNote(
            er_access_id=access.id,
            note_type=original.note_type,
            corrects_note_id=original.id,
            recorded_at=utcnow(),
            author_id=actor.user_id or "",
            author_role=actor.role,
        )
        note.body_enc = body.strip()
        await self.repo.add_note(note)
        await self.audit.record(
            action="er.note_corrected",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=original.id,
        )
        await self.session.commit()
        return note

    async def list_notes(self, *, actor: Actor, access_id: str) -> list[ErNote]:
        access = await self._access_or_404(access_id)
        rows = await self.repo.notes(access.id)
        await self.audit.record(
            action="er.notes_viewed",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return rows

    async def add_observation(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> Observation:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        kind = str(data.get("kind") or "VITAL_SIGNS").upper()
        if kind not in enums.OBSERVATION_KINDS:
            raise AppError(422, "adt.observation_kind_invalid", {"kind": kind})
        values = validate_vitals(data.get("values") or {})
        if not values:
            raise AppError(422, "adt.observation_values_required")
        from opencare.domain.adt import compute_news2

        news2 = compute_news2(values)
        row = Observation(
            encounter_id=access.encounter_id,
            context="ER",
            kind=kind,
            measured_at=utcnow(),
            recorded_by=actor.user_id or "",
            news2_score=news2.score,
            is_abnormal=news2.is_abnormal,
            gcs_total=int(values["gcs_total"]) if "gcs_total" in values else None,
            pain_nrs=int(values["pain_nrs"]) if "pain_nrs" in values else None,
        )
        row.values_json_enc = json.dumps(values, sort_keys=True)
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="er.observation_added",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=f"news2={news2.score}",
        )
        await self.session.commit()
        return row

    async def add_medication(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErMedicationAdmin:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        drug = str(data.get("drug_name") or "").strip()
        if len(drug) < 2:
            raise AppError(422, "er.drug_name_required")
        row = ErMedicationAdmin(
            er_access_id=access.id,
            dose=str(data.get("dose") or "").strip() or "n.d.",
            route=str(data.get("route") or "").strip() or "EV",
            administered_at=utcnow(),
            administered_by=actor.user_id or "",
        )
        row.drug_name_enc = drug
        row.notes_enc = _text(data.get("notes"))
        await self.repo.add_medication(row)
        await self.audit.record(
            action="er.medication_added",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=drug[:80],
        )
        await self.session.commit()
        return row

    async def add_procedure(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErProcedure:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        description = str(data.get("description") or "").strip()
        if len(description) < 3:
            raise AppError(422, "er.procedure_description_required")
        row = ErProcedure(
            er_access_id=access.id,
            code=str(data.get("code") or "").strip() or "ND",
            performed_at=utcnow(),
            performed_by=actor.user_id,
        )
        row.description_enc = description
        row.notes_enc = _text(data.get("notes"))
        await self.repo.add_procedure(row)
        await self.audit.record(
            action="er.procedure_added",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=row.code,
        )
        await self.session.commit()
        return row

    async def request_consultation(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErConsultation:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        specialty = str(data.get("specialty") or "").strip()
        if len(specialty) < 2:
            raise AppError(422, "er.consultation_specialty_required")
        row = ErConsultation(
            er_access_id=access.id,
            specialty=specialty,
            requested_by=actor.user_id,
            requested_at=utcnow(),
            status="REQUESTED",
        )
        await self.repo.add_consultation(row)
        await self.audit.record(
            action="er.consultation_requested",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=specialty,
        )
        await self.session.commit()
        return row

    async def answer_consultation(
        self,
        *,
        actor: Actor,
        access_id: str,
        consultation_id: str,
        data: Mapping[str, Any],
    ) -> ErConsultation:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        row = await self.repo.get_consultation(consultation_id)
        if row is None or row.er_access_id != access.id:
            raise AppError(404, "er.consultation_not_found", {"id": consultation_id})
        outcome = str(data.get("outcome") or "").strip()
        if len(outcome) < 3:
            raise AppError(422, "er.consultation_outcome_required")
        row.outcome_enc = outcome
        row.consultant_id = str(data.get("consultant_id") or "").strip() or actor.user_id
        row.answered_at = utcnow()
        row.status = "ANSWERED"
        await self.session.flush()
        await self.audit.record(
            action="er.consultation_answered",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=row.specialty,
        )
        await self.session.commit()
        return row

    async def consultations(self, access_id: str) -> list[ErConsultation]:
        access = await self._access_or_404(access_id)
        return await self.repo.consultations(access.id)

    async def add_family_communication(
        self, *, actor: Actor, access_id: str, data: Mapping[str, Any]
    ) -> ErFamilyCommunication:
        access = await self._access_or_404(access_id)
        self._ensure_open(access)
        recipient = str(data.get("recipient_name") or "").strip()
        content = str(data.get("content") or "").strip()
        if len(recipient) < 2 or len(content) < 3:
            raise AppError(422, "er.family_communication_invalid")
        row = ErFamilyCommunication(
            er_access_id=access.id,
            recipient_name=recipient[:120],
            relationship=_text(data.get("relationship")),
            occurred_at=utcnow(),
            author_id=actor.user_id or "",
        )
        row.content_enc = content
        await self.repo.add_family_communication(row)
        await self.audit.record(
            action="er.family_communication_added",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
        )
        await self.session.commit()
        return row

    # -- chiusura ---------------------------------------------------------
    async def close_access(
        self,
        *,
        actor: Actor,
        access_id: str,
        data: Mapping[str, Any],
        permissions: set[str],
    ) -> ErClosure:
        access = await self._access_or_404(access_id)
        if access.closed_at is not None:
            raise AppError(409, "er.access_closed")
        outcome = str(data.get("outcome") or "").upper()
        diagnosis = _text(data.get("diagnosis"))
        reason = _text(data.get("closure_reason") or data.get("reason"))
        destination = _text(data.get("destination"))
        validate_closure(
            outcome=outcome,
            diagnosis=diagnosis,
            reason=reason,
            destination=destination,
        )
        check_er_transition(
            access.state,
            closure_state(outcome),
            permissions=permissions,
            reason=reason,
        )
        now = utcnow()
        closure = ErClosure(
            er_access_id=access.id,
            outcome=outcome,
            icd10_code=_text(data.get("icd10_code")),
            destination=destination,
            closed_at=now,
            doctor_id=str(data.get("doctor_id") or "").strip() or actor.user_id,
            ticket_due=ticket_due_for(
                access.current_triage_code, exempt=bool(data.get("ticket_exempt"))
            ),
        )
        closure.anamnesis_enc = _text(data.get("anamnesis"))
        closure.objective_exam_enc = _text(data.get("objective_exam"))
        closure.diagnosis_enc = diagnosis
        closure.therapy_enc = _text(data.get("therapy"))
        closure.prognosis_enc = _text(data.get("prognosis"))
        closure.discharge_instructions_enc = _text(data.get("discharge_instructions"))
        closure.follow_up_enc = _text(data.get("follow_up"))
        closure.notes_enc = _text(data.get("notes"))
        await self.repo.add_closure(closure)
        await self.session.flush()

        await ReportMirror(self.session, self.settings).upsert(
            actor=actor,
            patient_id=access.patient_id,
            encounter_id=access.encounter_id,
            kind="ER",
            source_type="er_closure",
            source_id=closure.id,
            plain_text=_closure_plain_text(closure),
            diagnosis=diagnosis,
            icd10_code=closure.icd10_code,
            content={
                "appointments": normalize_appointments(data.get("appointments")),
                "drugs": normalize_drugs(data.get("drugs")),
            },
            signed=True,
            signer_id=closure.doctor_id,
            signer_role=actor.role,
        )

        await self._record_transition(
            access,
            outcome,
            actor=actor,
            reason=reason or f"chiusura: {outcome}",
            forced=False,
            now=now,
        )
        access.state = outcome
        access.closed_at = now
        access.state_version += 1
        if outcome == "DECEASED":
            patient = await self._patient(access.patient_id)
            patient.status = "DECEASED"
        await self._sync_patient_location(access, actor=actor, event="er.access_closed")
        await self.audit.record(
            action="er.access_closed",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=f"outcome={outcome} ticket={closure.ticket_due}",
        )
        await self.session.commit()
        return closure

    async def closure(self, access_id: str) -> ErClosure:
        access = await self._access_or_404(access_id)
        closure = await self.repo.get_closure(access.id)
        if closure is None:
            raise AppError(404, "er.closure_not_found", {"id": access_id})
        return closure

    # -- tabellone e statistiche -----------------------------------------
    async def board(self) -> ErBoard:
        now = utcnow()
        rows = await self.repo.open_board_rows()
        accesses: list[BoardAccess] = []
        counts: dict[str, int] = {color: 0 for color in enums.TRIAGE_COLORS}
        waiting = 0
        boarding = 0
        for row in rows:
            color = row["current_triage_code"]
            if color:
                counts[color] = counts.get(color, 0) + 1
            target = row["triage_target"] or row["wait_target_minutes"]
            overdue = bool(
                is_overdue(triaged_at=row["triaged_at"], target_minutes=target, now=now)
            )
            if row["state"] == "WAITING_ADMISSION":
                boarding += 1
            if row["triaged_at"] and not row["visit_started_at"]:
                waiting += 1
            access = ErAccess(
                id=row["id"],
                encounter_id="",
                patient_id=row["patient_id"],
                access_number=row["access_number"],
                arrival_mode="WALK_IN",
                state=row["state"],
                registered_at=row["registered_at"],
                created_by="",
                current_triage_code=color,
                current_room_id=row["current_room_id"],
                current_clinician_id=row["current_clinician_id"],
                triaged_at=row["triaged_at"],
                visit_started_at=row["visit_started_at"],
                wait_target_minutes=row["wait_target_minutes"],
                proposed_department_id=row["proposed_department_id"],
                state_version=0,
            )
            patient = Patient(
                id=row["patient_id"],
                chart_number=row["chart_number"],
                last_name=row["last_name"],
                first_name=row["first_name"],
                search_normalized="",
                sex=row["sex"],
                birth_date=row["birth_date"],
                status="ACTIVE",
                created_by="",
                version=1,
            )
            accesses.append(
                BoardAccess(
                    access=access,
                    patient=patient,
                    color=color,
                    room_code=row["room_code"],
                    clinician_name=row["clinician_name"],
                    door_to_triage_minutes=minutes_between(
                        row["registered_at"], row["triaged_at"]
                    ),
                    waiting_minutes=minutes_between(row["triaged_at"], now),
                    total_minutes=minutes_between(row["registered_at"], now) or 0,
                    overdue=overdue,
                )
            )

        rooms = await self.repo.er_rooms()
        occupancy: dict[str, int] = {}
        for row in rows:
            if row["current_room_id"]:
                occupancy[row["current_room_id"]] = (
                    occupancy.get(row["current_room_id"], 0) + 1
                )
        for room in rooms:
            room["occupancy"] = occupancy.get(room["id"], 0)
            room["available"] = max(room["capacity"] - room["occupancy"], 0)

        return ErBoard(
            generated_at=now,
            accesses=accesses,
            rooms=rooms,
            counts_by_color=counts,
            waiting_count=waiting,
            boarding_count=boarding,
        )

    async def metrics(
        self, *, from_ts: datetime | None = None, to_ts: datetime | None = None
    ) -> dict[str, Any]:
        to_ts = to_ts or utcnow()
        from_ts = from_ts or (to_ts.replace(hour=0, minute=0, second=0, microsecond=0))
        rows = await self.repo.access_rows(from_ts=from_ts, to_ts=to_ts, limit=10000)
        door_to_triage = [
            minutes
            for minutes in (
                minutes_between(row["registered_at"], row["triaged_at"]) for row in rows
            )
            if minutes is not None
        ]
        triage_to_visit = [
            minutes
            for minutes in (
                minutes_between(row["triaged_at"], row["visit_started_at"]) for row in rows
            )
            if minutes is not None
        ]
        stays = [
            minutes
            for minutes in (
                minutes_between(row["registered_at"], row["closed_at"]) for row in rows
            )
            if minutes is not None
        ]
        closed = [row for row in rows if row["closed_at"] is not None]
        abandoned = [
            row
            for row in closed
            if row["state"] in ("LEFT_BEFORE_VISIT", "LEFT_DURING_CARE")
        ]
        colors: dict[str, int] = {color: 0 for color in enums.TRIAGE_COLORS}
        for row in rows:
            color = row["current_triage_code"]
            if color:
                colors[color] = colors.get(color, 0) + 1
        return {
            "from": from_ts,
            "to": to_ts,
            "registered": len(rows),
            "closed": len(closed),
            "abandoned": len(abandoned),
            "abandonment_rate": round(len(abandoned) / len(rows), 4) if rows else 0.0,
            "door_to_triage": _stats(door_to_triage),
            "triage_to_visit": _stats(triage_to_visit),
            "length_of_stay": _stats(stays),
            "color_mix": colors,
        }

    async def overcrowding(self) -> dict[str, Any]:
        board = await self.board()
        capacity = sum(int(room["capacity"]) for room in board.rooms)
        active = len(board.accesses)
        red = board.counts_by_color.get("RED", 0)
        critical: dict[str, int] = {}
        for item in board.accesses:
            if item.access.state == "WAITING_ADMISSION" and item.access.proposed_department_id:
                key = item.access.proposed_department_id
                critical[key] = critical.get(key, 0) + 1
        departments: list[dict[str, Any]] = []
        for department_id, count in critical.items():
            department = await self.repo.get_department(department_id)
            departments.append(
                {
                    "department_id": department_id,
                    "department_code": department.code if department else None,
                    "department_name": department.name if department else None,
                    "boarding": count,
                }
            )
        return {
            "capacity": capacity,
            "active": active,
            "occupancy_ratio": round(active / capacity, 4) if capacity else None,
            "boarding": board.boarding_count,
            "red": red,
            "level": overcrowding_level(
                active=active, capacity=capacity, boarding=board.boarding_count, red=red
            ),
            "thresholds": {
                "busy_ratio": 0.75,
                "overloaded_ratio": 1.0,
                "boarding_busy": 1,
                "boarding_overloaded": 3,
                "red_busy": 2,
                "red_overloaded": 3,
            },
            "departments": sorted(departments, key=lambda item: -item["boarding"]),
        }

    async def register(
        self,
        *,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
        limit: int = 1000,
    ) -> list[dict]:
        to_ts = to_ts or (utcnow() + timedelta(days=1))
        from_ts = from_ts or (to_ts - timedelta(days=30))
        return await self.repo.access_rows(from_ts=from_ts, to_ts=to_ts, limit=limit)

    async def register_csv(
        self, *, from_ts: datetime | None = None, to_ts: datetime | None = None
    ) -> str:
        rows = await self.register(from_ts=from_ts, to_ts=to_ts)
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
        writer.writerow(
            [
                "numero",
                "cartella",
                "cognome",
                "nome",
                "sesso",
                "arrivo",
                "codice",
                "stato",
                "accettazione",
                "triage",
                "chiusura",
                "esito",
                "ticket",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    row["access_number"],
                    row["chart_number"],
                    row["last_name"],
                    row["first_name"],
                    row["sex"],
                    row["arrival_mode"],
                    row["current_triage_code"] or "",
                    row["state"],
                    _iso(row["registered_at"]),
                    _iso(row["triaged_at"]),
                    _iso(row["closed_at"]),
                    row["closure_outcome"] or "",
                    "SI" if row["ticket_due"] else "NO",
                ]
            )
        return buffer.getvalue()

    async def list_triage_codes(self) -> list[TriageCode]:
        return await self.repo.triage_codes()

    async def list_triage_rules(self) -> list[TriageRule]:
        return await self.repo.rules()

    # -- interni ----------------------------------------------------------
    async def _resolve_patient(self, *, actor: Actor, data: Mapping[str, Any]) -> Patient:
        patient_id = str(data.get("patient_id") or "").strip()
        if patient_id:
            patient = await self._patient(patient_id)
            if patient.status != "ACTIVE":
                raise AppError(409, "patient.record_not_editable", {"status": patient.status})
            return patient
        if not data.get("last_name") or not data.get("first_name"):
            raise AppError(422, "er.patient_required")
        service = PatientService(self.session, self.settings)
        return await service.create(
            actor=actor,
            data={
                key: data[key]
                for key in (
                    "last_name",
                    "first_name",
                    "birth_date",
                    "sex",
                    "birth_place",
                    "fiscal_code",
                    "phone",
                    "address",
                )
                if data.get(key)
            },
            force=bool(data.get("force")),
        )

    async def _patient(self, patient_id: str) -> Patient:
        patient = await self.repo.get_patient(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        return patient

    async def _access_or_404(self, access_id: str) -> ErAccess:
        access = await self.repo.get_access(access_id)
        if access is None:
            raise AppError(404, "er.access_not_found", {"id": access_id})
        return access

    async def _detail(self, access: ErAccess) -> ErAccessDetail:
        patient = await self._patient(access.patient_id)
        encounter = await self.repo.get_encounter(access.encounter_id)
        if encounter is None:
            raise AppError(500, "er.encounter_missing")
        room = (
            await self.repo.get_room(access.current_room_id)
            if access.current_room_id
            else None
        )
        return ErAccessDetail(
            access=access,
            patient=patient,
            encounter=encounter,
            triages=await self.repo.triages(access.id),
            transitions=await self.repo.transitions(access.id),
            closure=await self.repo.get_closure(access.id),
            room=room,
        )

    async def _rule_specs(self) -> list[TriageRuleSpec]:
        specs: list[TriageRuleSpec] = []
        for row in await self.repo.rules():
            try:
                conditions = json.loads(row.conditions_json)
            except ValueError:
                conditions = []
            if not isinstance(conditions, list):
                conditions = []
            specs.append(
                TriageRuleSpec(
                    name=row.name,
                    priority=row.priority,
                    output_code=row.output_code,
                    score=row.score,
                    explanation_key=row.explanation_key,
                    conditions=tuple(conditions),
                )
            )
        return specs

    async def _suggest(
        self, patient: Patient, data: Mapping[str, Any]
    ) -> TriageSuggestion:
        from opencare.domain.patient import age_years

        values: dict[str, Any] = {
            key: data.get(key) for key in TRIAGE_VITALS if data.get(key) is not None
        }
        from opencare.domain.adt import compute_news2

        news2 = compute_news2(
            {
                "respiratory_rate": data.get("respiratory_rate"),
                "spo2": data.get("spo2"),
                "on_oxygen": data.get("on_oxygen"),
                "systolic_bp": data.get("systolic_bp"),
                "pulse": data.get("heart_rate"),
                "temperature": data.get("temperature"),
                "consciousness": data.get("consciousness") or "A",
            }
        )
        facts: dict[str, Any] = {
            **{key: values.get(key) for key in values},
            "news2": news2.score,
            "pregnant": bool(data.get("pregnant")),
            "trauma": bool(data.get("trauma")),
            "age": age_years(patient.birth_date),
        }
        return suggest_code(await self._rule_specs(), facts)

    async def _record_triage(
        self, *, actor: Actor, access: ErAccess, data: Mapping[str, Any], retriage: bool
    ) -> ErTriage:
        patient = await self._patient(access.patient_id)
        suggestion = await self._suggest(patient, data)
        assigned = str(data.get("code_assigned") or "").upper() or suggestion.code
        if not assigned:
            raise AppError(422, "er.triage_code_required")
        if await self.repo.triage_code(assigned) is None:
            raise AppError(422, "er.triage_code_invalid", {"code": assigned})
        validate_triage_assignment(
            assigned=assigned,
            suggested=suggestion.code,
            override_reason=_text(data.get("override_reason")),
        )
        code = await self.repo.triage_code(assigned)
        assert code is not None
        now = utcnow()
        row = ErTriage(
            er_access_id=access.id,
            sequence=await self.repo.next_triage_sequence(access.id),
            code_assigned=assigned,
            code_suggested=suggestion.code,
            assessed_at=now,
            nurse_id=actor.user_id,
            pregnant=bool(data.get("pregnant")),
            trauma=bool(data.get("trauma")),
            pathways=_text(data.get("pathways")),
            pa_systolic=_int(data.get("systolic_bp")),
            pa_diastolic=_int(data.get("diastolic_bp")),
            heart_rate=_int(data.get("heart_rate")),
            respiratory_rate=_int(data.get("respiratory_rate")),
            spo2=_int(data.get("spo2")),
            temperature=_float(data.get("temperature")),
            glucose=_int(data.get("glucose")),
            pain_nrs=_int(data.get("pain_nrs")),
            gcs_total=_int(data.get("gcs_total")),
            fast_track_id=_text(data.get("fast_track_id")),
        )
        from opencare.domain.adt import compute_news2

        row.news2 = compute_news2(
            {
                "respiratory_rate": data.get("respiratory_rate"),
                "spo2": data.get("spo2"),
                "on_oxygen": data.get("on_oxygen"),
                "systolic_bp": data.get("systolic_bp"),
                "pulse": data.get("heart_rate"),
                "temperature": data.get("temperature"),
                "consciousness": data.get("consciousness") or "A",
            }
        ).score
        row.chief_complaint_enc = _text(data.get("chief_complaint"))
        row.nurse_notes_enc = _text(data.get("nurse_notes"))
        row.override_reason = _text(data.get("override_reason"))
        await self.repo.add_triage(row)

        access.current_triage_code = assigned
        access.wait_target_minutes = code.target_minutes
        if not retriage:
            access.triaged_at = now
            await self._record_transition(
                access,
                "TRIAGED",
                actor=actor,
                reason=f"triage {assigned}",
                forced=False,
                now=now,
            )
            access.state = "TRIAGED"
        else:
            await self.repo.add_transition(
                ErStateTransition(
                    er_access_id=access.id,
                    from_state=access.state,
                    to_state=access.state,
                    reason=f"ritriage {assigned}",
                    actor_id=actor.user_id,
                    actor_role=actor.role,
                    occurred_at=now,
                    duration_seconds=0,
                )
            )
        access.state_version += 1
        encounter = await self.repo.get_encounter(access.encounter_id)
        await self._project_status(
            patient_id=access.patient_id,
            location="IN_ER",
            condition=self._condition_for(assigned),
            encounter_id=access.encounter_id,
            department_id=encounter.department_id if encounter else None,
            source_event="er.retriage" if retriage else "er.triaged",
            actor=actor,
        )
        await self.audit.record(
            action="er.retriage_recorded" if retriage else "er.triage_recorded",
            entity="er_access",
            entity_id=access.id,
            patient_id=access.patient_id,
            actor=actor,
            reason=(
                f"{assigned} suggested={suggestion.code} "
                f"sequence={row.sequence}"
            ),
        )
        await self.session.commit()
        return row

    async def _record_transition(
        self,
        access: ErAccess,
        target: str,
        *,
        actor: Actor,
        reason: str,
        forced: bool,
        now: datetime,
    ) -> ErStateTransition:
        last = await self.repo.last_transition(access.id)
        duration = None
        if last is not None:
            duration = max(int((now - last.occurred_at).total_seconds()), 0)
        return await self.repo.add_transition(
            ErStateTransition(
                er_access_id=access.id,
                from_state=access.state,
                to_state=target,
                reason=reason,
                actor_id=actor.user_id,
                actor_role=actor.role,
                occurred_at=now,
                duration_seconds=duration,
                forced=forced,
            )
        )

    async def _link_admission(self, access: ErAccess, data: Mapping[str, Any]) -> None:
        admission_id = str(data.get("admission_id") or "").strip()
        if not admission_id:
            raise AppError(422, "er.admission_required")
        admission: Admission | None = await self.repo.get_admission(admission_id)
        if admission is None:
            raise AppError(404, "adt.admission_not_found", {"id": admission_id})
        if admission.er_access_id != access.id:
            raise AppError(409, "er.admission_mismatch")
        if admission.discharged_at is not None:
            raise AppError(409, "adt.admission_closed")

    async def _reopen(self, access: ErAccess) -> None:
        access.closed_at = None

    async def _sync_patient_location(
        self, access: ErAccess, *, actor: Actor, event: str
    ) -> None:
        state = access.state
        if state in ("DISCHARGED",):
            location, condition = "DISCHARGED", "STABLE"
        elif state == "TRANSFERRED":
            location, condition = "TRANSFERRED", "STABLE"
        elif state == "DECEASED":
            location, condition = "DECEASED", "CRITICAL"
        elif state in ("LEFT_BEFORE_VISIT", "LEFT_DURING_CARE", "REFUSED_CARE", "ADMITTED"):
            return
        else:
            location, condition = "IN_ER", self._condition_for(access.current_triage_code)
        encounter = await self.repo.get_encounter(access.encounter_id)
        await self._project_status(
            patient_id=access.patient_id,
            location=location,
            condition=condition,
            encounter_id=access.encounter_id,
            department_id=encounter.department_id if encounter else None,
            room_id=access.current_room_id,
            source_event=event,
            actor=actor,
        )

    async def _project_status(
        self,
        *,
        patient_id: str,
        location: str,
        condition: str,
        source_event: str,
        actor: Actor,
        encounter_id: str | None = None,
        department_id: str | None = None,
        room_id: str | None = None,
    ) -> None:
        now = utcnow()
        open_row = await self.patients.open_history_row(patient_id)
        if open_row is not None:
            await self.patients.close_history(open_row.id, now)
        status = await self.patients.get_status(patient_id)
        if status is None:
            status = PatientStatus(patient_id=patient_id)
            await self.patients.add_status(status)
        status.location_type = location
        status.clinical_condition = condition
        status.department_id = department_id
        status.room_id = room_id
        status.bed_id = None
        status.encounter_id = encounter_id
        status.updated_by = actor.user_id
        await self.patients.add_history(
            PatientStatusHistory(
                patient_id=patient_id,
                location_type=location,
                encounter_id=encounter_id,
                department_id=department_id,
                bed_id=None,
                clinical_condition=condition,
                source_event=source_event,
                from_at=now,
                actor_id=actor.user_id,
            )
        )

    @staticmethod
    def _condition_for(color: str | None) -> str:
        if color == "RED":
            return "CRITICAL"
        if color in ("ORANGE", "BLUE"):
            return "OBSERVATION"
        return "STABLE"

    @staticmethod
    def _ensure_open(access: ErAccess) -> None:
        if access.closed_at is not None:
            raise AppError(409, "er.access_closed")


def _text(value: Any) -> str | None:
    text = str(value).strip() if value not in (None, "") else ""
    return text or None


def _closure_plain_text(closure: ErClosure) -> str:
    parts: list[str] = []
    for title, value in (
        ("Anamnesi", closure.anamnesis_enc),
        ("Esame obiettivo", closure.objective_exam_enc),
        ("Diagnosi", closure.diagnosis_enc),
        ("Terapia", closure.therapy_enc),
        ("Prognosi", closure.prognosis_enc),
        ("Istruzioni alla dimissione", closure.discharge_instructions_enc),
        ("Follow-up", closure.follow_up_enc),
    ):
        if value:
            parts.append(f"{title}: {value}")
    if closure.destination:
        parts.append(f"Destinazione: {closure.destination}")
    return "\n\n".join(parts)


def _int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _iso(value: datetime | None) -> str:
    return value.isoformat(timespec="seconds") if value else ""


def _stats(values: list[int]) -> dict[str, float | int | None]:
    if not values:
        return {"count": 0, "avg": None, "median": None, "max": None}
    return {
        "count": len(values),
        "avg": round(mean(values), 1),
        "median": median(values),
        "max": max(values),
    }
