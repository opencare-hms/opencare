# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso dell'anagrafica pazienti (Fase 2).

Regole applicate qui, non nei router (ADR-03):

- doppio controllo dei duplicati prima della creazione, con conferma esplicita;
- numerazione di cartella e codici provvisori presi da ``sequence_counters``;
- identificatori cifrati con blind index e unicità per tipo;
- stato del paziente con storico append-only e override motivato;
- fusione reversibile con traccia delle righe spostate;
- anonimizzazione GDPR che svuota i dati identificativi senza cancellare la
  storia clinica (ADR-18).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.crypto import derive_key, get_encryptor, normalize_identifier
from opencare.core.errors import AppError
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Patient,
    PatientAlert,
    PatientConsent,
    PatientIdentifier,
    PatientMerge,
    PatientNextOfKin,
    PatientStatus,
    PatientStatusHistory,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.domain.patient import (
    PROVISIONAL_FIRST_NAME,
    PROVISIONAL_LAST_NAME,
    age_years,
    build_search_normalized,
    duplicate_score,
    format_chart_number,
    format_provisional_code,
    merge_blockers,
    normalize_fiscal_code,
    validate_fiscal_code,
    validate_identifier,
)
from opencare.repositories.patients import PatientRepository
from opencare.search.patient_search import (
    PatientSearchQuery,
    PatientSearchResult,
    SqlitePatientSearchBackend,
)
from opencare.services.audit import AuditService

_IDENTIFIER_FIELDS = {
    "fiscal_code": "FISCAL_CODE",
    "health_card": "HEALTH_CARD",
    "stp_code": "STP",
    "eni_code": "ENI",
}
_EDITABLE_FIELDS = {
    "last_name",
    "first_name",
    "aliases",
    "birth_date",
    "birth_place",
    "sex",
    "blood_group",
    "nationality",
    "phone",
    "email",
    "address",
    "allergies",
    "clinical_notes",
    "identity_confirmed",
    *_IDENTIFIER_FIELDS,
}


@dataclass(frozen=True)
class PatientDetail:
    patient: Patient
    identifiers: list[PatientIdentifier] = field(default_factory=list)
    alerts: list[PatientAlert] = field(default_factory=list)
    consents: list[PatientConsent] = field(default_factory=list)
    next_of_kin: list[PatientNextOfKin] = field(default_factory=list)
    status: PatientStatus | None = None
    status_history: list[PatientStatusHistory] = field(default_factory=list)

    @property
    def active_alerts(self) -> list[PatientAlert]:
        return [alert for alert in self.alerts if alert.active_to is None]


@dataclass(frozen=True)
class MergePreview:
    source: Patient
    target: Patient
    score: int
    reasons: tuple[str, ...]
    counts: dict[str, int]
    confirm_token: str


class PatientService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.patients = PatientRepository(session)
        self.audit = AuditService(session)
        self.search_backend = SqlitePatientSearchBackend(session)

    # -- lettura ----------------------------------------------------------
    async def get_or_404(self, patient_id: str) -> Patient:
        patient = await self.patients.get(patient_id)
        if patient is None:
            raise AppError(404, "patient.not_found", {"patient_id": patient_id})
        return patient

    async def search(
        self, *, actor: Actor, query: PatientSearchQuery
    ) -> PatientSearchResult:
        result = await self.search_backend.search(query)
        # Nessun testo di ricerca nell'audit: sarebbe un dato personale in più.
        await self.audit.record(
            action="patient.searched", entity="patient", actor=actor
        )
        await self.session.commit()
        return result

    async def detail(self, *, actor: Actor, patient_id: str) -> PatientDetail:
        patient = await self.get_or_404(patient_id)
        detail = PatientDetail(
            patient=patient,
            identifiers=await self.patients.list_identifiers(patient_id),
            alerts=await self.patients.list_alerts(patient_id),
            consents=await self.patients.list_consents(patient_id),
            next_of_kin=await self.patients.list_next_of_kin(patient_id),
            status=await self.patients.get_status(patient_id),
            status_history=await self.patients.list_status_history(patient_id),
        )
        await self.audit.record(
            action="patient.viewed",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return detail

    # -- creazione --------------------------------------------------------
    async def create(
        self, *, actor: Actor, data: Mapping[str, Any], force: bool = False
    ) -> Patient:
        last_name = _required_text(data, "last_name")
        first_name = _required_text(data, "first_name")
        birth_date = _as_date(data.get("birth_date"))
        _validate_birth_date(birth_date)
        sex = _validate_sex(data.get("sex", "U"))
        blood_group = _validate_blood_group(data.get("blood_group"))
        fiscal_code = _validate_fiscal_code(data.get("fiscal_code"))

        candidates = await self._duplicate_candidates(
            last_name=last_name,
            first_name=first_name,
            birth_date=birth_date,
            fiscal_code=fiscal_code,
        )
        if candidates and not force:
            raise AppError(
                409, "patient.duplicate_suspected", {"candidates": candidates}
            )
        if fiscal_code:
            # Il codice fiscale resta unico anche con force=true: due cartelle
            # attive con lo stesso CF violerebbero l'indice unico parziale.
            owner = await self.patients.find_by_fiscal_code(
                get_encryptor().blind_index(fiscal_code)
            )
            if owner is not None:
                raise AppError(409, "patient.identifier_taken", {"kind": "FISCAL_CODE"})

        number = await self.patients.next_number("CHART", utcnow().year, "CART")
        patient = Patient(
            chart_number=format_chart_number(utcnow().year, number),
            last_name=last_name,
            first_name=first_name,
            aliases=_optional_text(data.get("aliases")),
            search_normalized=build_search_normalized(
                last_name, first_name, _optional_text(data.get("aliases"))
            ),
            birth_date=birth_date,
            birth_place=_optional_text(data.get("birth_place")),
            sex=sex,
            blood_group=blood_group,
            nationality=_optional_text(data.get("nationality")),
            status="ACTIVE",
            identity_confirmed=bool(data.get("identity_confirmed", True)),
            is_provisional=False,
            version=1,
            created_by=actor.user_id or "",
        )
        patient.phone = _optional_text(data.get("phone"))
        patient.email = _optional_text(data.get("email"))
        patient.address = _optional_text(data.get("address"))
        patient.allergies = _optional_text(data.get("allergies"))
        patient.clinical_notes = _optional_text(data.get("clinical_notes"))
        if fiscal_code:
            _set_identifier_columns(patient, "FISCAL_CODE", fiscal_code)
        for field_name, kind in _IDENTIFIER_FIELDS.items():
            if kind == "FISCAL_CODE":
                continue
            _set_identifier_columns(patient, kind, data.get(field_name))
        await self.patients.add(patient)

        for field_name, kind in _IDENTIFIER_FIELDS.items():
            value = data.get(field_name)
            if value:
                await self._insert_identifier(
                    patient=patient, kind=kind, value=str(value), actor=actor
                )

        for alert in data.get("alerts") or []:
            await self._create_alert(patient=patient, payload=alert, actor=actor)
        for kin in data.get("next_of_kin") or []:
            await self._create_next_of_kin(patient=patient, payload=kin, actor=actor)

        await self.audit.record(
            action="patient.created",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"chart={patient.chart_number}"
            + (f" forced={candidates[0]['score']}" if force and candidates else ""),
            after_hash=_snapshot_hash(patient),
        )
        await self.session.commit()
        return patient

    async def create_provisional(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> Patient:
        sex = _validate_sex(data.get("sex", "U"))
        year = utcnow().year
        chart_value = await self.patients.next_number("CHART", year, "CART")
        provisional_value = await self.patients.next_number(
            "PROVISIONAL", year, "SCON"
        )
        patient = Patient(
            chart_number=format_chart_number(year, chart_value),
            last_name=PROVISIONAL_LAST_NAME,
            first_name=PROVISIONAL_FIRST_NAME,
            search_normalized=build_search_normalized(
                PROVISIONAL_LAST_NAME, PROVISIONAL_FIRST_NAME
            ),
            sex=sex,
            status="ACTIVE",
            identity_confirmed=False,
            is_provisional=True,
            provisional_code=format_provisional_code(year, provisional_value),
            version=1,
            created_by=actor.user_id or "",
        )
        patient.phone = _optional_text(data.get("phone"))
        patient.address = _optional_text(data.get("address"))
        await self.patients.add(patient)
        await self.audit.record(
            action="patient.provisional_created",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=patient.provisional_code,
            after_hash=_snapshot_hash(patient),
        )
        await self.session.commit()
        return patient

    # -- aggiornamento ----------------------------------------------------
    async def update(
        self,
        *,
        actor: Actor,
        patient_id: str,
        changes: Mapping[str, Any],
        expected_version: int | None,
    ) -> Patient:
        patient = await self.get_or_404(patient_id)
        if patient.status in ("MERGED", "ANONYMIZED"):
            raise AppError(409, "patient.record_not_editable", {"status": patient.status})
        if not patient.identity_confirmed:
            raise AppError(422, "patient.identity_not_confirmed")
        if expected_version is None or patient.version != expected_version:
            raise AppError(
                412,
                "patient.version_mismatch",
                {"expected": expected_version, "current": patient.version},
            )

        unknown = set(changes) - _EDITABLE_FIELDS
        if unknown:
            raise AppError(
                422, "patient.field_not_editable", {"fields": sorted(unknown)}
            )
        before_hash = _snapshot_hash(patient)

        for field_name in ("last_name", "first_name"):
            if field_name in changes:
                value = str(changes[field_name] or "").strip()
                if not value:
                    raise AppError(422, "patient.name_required", {"field": field_name})
                setattr(patient, field_name, value)
        if "aliases" in changes:
            patient.aliases = _optional_text(changes["aliases"])
        if "birth_date" in changes:
            birth_date = _as_date(changes["birth_date"])
            _validate_birth_date(birth_date)
            patient.birth_date = birth_date
        if "birth_place" in changes:
            patient.birth_place = _optional_text(changes["birth_place"])
        if "sex" in changes:
            patient.sex = _validate_sex(changes["sex"])
        if "blood_group" in changes:
            patient.blood_group = _validate_blood_group(changes["blood_group"])
        if "nationality" in changes:
            patient.nationality = _optional_text(changes["nationality"])
        for field_name in ("phone", "email", "address", "allergies", "clinical_notes"):
            if field_name in changes:
                setattr(patient, field_name, _optional_text(changes[field_name]))
        if "identity_confirmed" in changes:
            patient.identity_confirmed = bool(changes["identity_confirmed"])

        patient.search_normalized = build_search_normalized(
            patient.last_name, patient.first_name, patient.aliases
        )
        for field_name, kind in _IDENTIFIER_FIELDS.items():
            if field_name in changes:
                await self._sync_identifier(
                    patient=patient, kind=kind, value=changes[field_name], actor=actor
                )

        patient.version += 1
        await self.session.flush()
        await self.audit.record(
            action="patient.updated",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"fields={','.join(sorted(changes))}",
            before_hash=before_hash,
            after_hash=_snapshot_hash(patient),
        )
        await self.session.commit()
        return patient

    async def confirm_identity(
        self, *, actor: Actor, patient_id: str, data: Mapping[str, Any]
    ) -> Patient:
        patient = await self.get_or_404(patient_id)
        if not patient.is_provisional:
            raise AppError(422, "patient.not_provisional", {"patient_id": patient_id})
        if patient.status != "ACTIVE":
            raise AppError(409, "patient.record_not_editable", {"status": patient.status})

        before_hash = _snapshot_hash(patient)
        last_name = _required_text(data, "last_name")
        first_name = _required_text(data, "first_name")
        birth_date = _as_date(data.get("birth_date"))
        _validate_birth_date(birth_date)
        fiscal_code = _validate_fiscal_code(data.get("fiscal_code"))

        patient.last_name = last_name
        patient.first_name = first_name
        patient.aliases = _optional_text(data.get("aliases"))
        patient.birth_date = birth_date
        patient.birth_place = _optional_text(data.get("birth_place"))
        patient.sex = _validate_sex(data.get("sex", patient.sex))
        patient.blood_group = _validate_blood_group(data.get("blood_group"))
        patient.nationality = _optional_text(data.get("nationality"))
        patient.search_normalized = build_search_normalized(
            last_name, first_name, patient.aliases
        )
        patient.is_provisional = False
        patient.identity_confirmed = True
        if fiscal_code:
            await self._sync_identifier(
                patient=patient, kind="FISCAL_CODE", value=fiscal_code, actor=actor
            )
        for field_name in ("health_card", "stp_code", "eni_code"):
            if data.get(field_name):
                await self._sync_identifier(
                    patient=patient,
                    kind=_IDENTIFIER_FIELDS[field_name],
                    value=data[field_name],
                    actor=actor,
                )
        patient.version += 1
        await self.session.flush()
        await self.audit.record(
            action="patient.identity_confirmed",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=patient.provisional_code,
            before_hash=before_hash,
            after_hash=_snapshot_hash(patient),
        )
        await self.session.commit()
        return patient

    # -- identificatori ---------------------------------------------------
    async def add_identifier(
        self,
        *,
        actor: Actor,
        patient_id: str,
        kind: str,
        value: str,
        valid_from: date | None = None,
        valid_to: date | None = None,
        issuer: str | None = None,
    ) -> PatientIdentifier:
        patient = await self.get_or_404(patient_id)
        _ensure_editable(patient)
        if kind not in enums.IDENTIFIER_KINDS:
            raise AppError(422, "patient.identifier_kind_invalid", {"kind": kind})
        identifier = await self._sync_identifier(
            patient=patient,
            kind=kind,
            value=value,
            actor=actor,
            valid_from=valid_from,
            valid_to=valid_to,
            issuer=issuer,
        )
        if identifier is None:
            raise AppError(422, "patient.identifier_invalid", {"kind": kind})
        await self.audit.record(
            action="patient.identifier_added",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=kind,
        )
        await self.session.commit()
        return identifier

    async def void_identifier(
        self, *, actor: Actor, patient_id: str, identifier_id: str, reason: str
    ) -> PatientIdentifier:
        patient = await self.get_or_404(patient_id)
        _ensure_editable(patient)
        identifier = await self.patients.get_identifier(identifier_id)
        if identifier is None or identifier.patient_id != patient_id:
            raise AppError(404, "patient.identifier_not_found", {"id": identifier_id})
        if identifier.voided_at is not None:
            raise AppError(409, "patient.identifier_already_void")
        if len(reason.strip()) < 5:
            raise AppError(422, "patient.void_reason_too_short", {"min_length": 5})

        identifier.voided_at = utcnow()
        identifier.voided_by = actor.user_id
        identifier.void_reason = reason.strip()
        for field_name, kind in _IDENTIFIER_FIELDS.items():
            if kind == identifier.kind:
                setattr(patient, f"{field_name}_enc", None)
                setattr(patient, f"{field_name}_bidx", None)
        patient.version += 1
        await self.session.flush()
        await self.audit.record(
            action="patient.identifier_voided",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{identifier.kind}: {reason.strip()[:120]}",
        )
        await self.session.commit()
        return identifier

    # -- allerte ----------------------------------------------------------
    async def create_alert(
        self, *, actor: Actor, patient_id: str, data: Mapping[str, Any]
    ) -> PatientAlert:
        patient = await self.get_or_404(patient_id)
        alert = await self._create_alert(patient=patient, payload=data, actor=actor)
        await self.audit.record(
            action="patient.alert_created",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=str(data.get("kind")),
        )
        await self.session.commit()
        return alert

    async def close_alert(
        self, *, actor: Actor, patient_id: str, alert_id: str, reason: str
    ) -> PatientAlert:
        await self.get_or_404(patient_id)
        alert = await self.patients.get_alert(alert_id)
        if alert is None or alert.patient_id != patient_id:
            raise AppError(404, "patient.alert_not_found", {"id": alert_id})
        if alert.active_to is not None:
            raise AppError(409, "patient.alert_already_closed")
        if len(reason.strip()) < 5:
            raise AppError(422, "patient.close_reason_too_short", {"min_length": 5})
        alert.active_to = utcnow()
        alert.closed_by = actor.user_id
        alert.close_reason = reason.strip()
        await self.session.flush()
        await self.audit.record(
            action="patient.alert_closed",
            entity="patient",
            entity_id=patient_id,
            patient_id=patient_id,
            actor=actor,
            reason=f"{alert.kind}: {reason.strip()[:120]}",
        )
        await self.session.commit()
        return alert

    # -- consensi ---------------------------------------------------------
    async def record_consent(
        self, *, actor: Actor, patient_id: str, data: Mapping[str, Any]
    ) -> PatientConsent:
        patient = await self.get_or_404(patient_id)
        kind = str(data.get("kind") or "").upper()
        if kind not in enums.CONSENT_KINDS:
            raise AppError(422, "patient.consent_kind_invalid", {"kind": kind})
        granted = bool(data.get("granted", True))
        now = utcnow()

        if not granted:
            active = await self.patients.active_consent(patient_id, kind)
            if active is None:
                raise AppError(409, "patient.consent_not_found", {"kind": kind})
            active.revoked_at = now
            await self.session.flush()
            await self.audit.record(
                action="patient.consent_revoked",
                entity="patient",
                entity_id=patient.id,
                patient_id=patient.id,
                actor=actor,
                reason=f"kind={kind}",
            )
            await self.session.commit()
            return active

        consent = PatientConsent(
            patient_id=patient.id,
            kind=kind,
            granted=True,
            version=_optional_text(data.get("version")),
            template_id=_optional_text(data.get("template_id")),
            document_id=_optional_text(data.get("document_id")),
            granted_at=now,
            recorded_by=actor.user_id or "",
        )
        consent.notes_enc = _optional_text(data.get("notes"))
        await self.patients.add_consent(consent)
        await self.audit.record(
            action="patient.consent_recorded",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"kind={kind}",
        )
        await self.session.commit()
        return consent

    # -- stato ------------------------------------------------------------
    async def override_status(
        self, *, actor: Actor, patient_id: str, data: Mapping[str, Any]
    ) -> PatientStatus:
        patient = await self.get_or_404(patient_id)
        reason = str(data.get("reason") or "").strip()
        if len(reason) < 10:
            raise AppError(422, "patient.override_reason_too_short", {"min_length": 10})
        location = str(data.get("location_type") or "NONE").upper()
        if location not in enums.LOCATION_TYPES:
            raise AppError(422, "patient.location_invalid", {"location_type": location})
        condition = str(data.get("clinical_condition") or "STABLE").upper()
        if condition not in enums.CLINICAL_CONDITIONS:
            raise AppError(422, "patient.condition_invalid", {"condition": condition})

        now = utcnow()
        open_row = await self.patients.open_history_row(patient.id)
        if open_row is not None:
            await self.patients.close_history(open_row.id, now)

        status = await self.patients.get_status(patient.id)
        if status is None:
            status = PatientStatus(patient_id=patient.id)
            await self.patients.add_status(status)
        status.location_type = location
        status.clinical_condition = condition
        status.department_id = _optional_text(data.get("department_id"))
        status.room_id = _optional_text(data.get("room_id"))
        status.bed_id = _optional_text(data.get("bed_id"))
        status.updated_by = actor.user_id

        await self.patients.add_history(
            PatientStatusHistory(
                patient_id=patient.id,
                location_type=location,
                department_id=status.department_id,
                bed_id=status.bed_id,
                clinical_condition=condition,
                source_event="manual_override",
                from_at=now,
                actor_id=actor.user_id,
                created_at=now,
            )
        )
        await self.session.flush()
        await self.audit.record(
            action="patient.status_overridden",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{location}/{condition}: {reason[:200]}",
        )
        await self.session.commit()
        return status

    # -- duplicati e fusione ----------------------------------------------
    async def duplicates(
        self, *, actor: Actor, patient_id: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        patient = await self.get_or_404(patient_id)
        candidates = await self._duplicate_candidates(
            last_name=patient.last_name,
            first_name=patient.first_name,
            birth_date=patient.birth_date,
            fiscal_code=patient.fiscal_code,
            exclude_id=patient.id,
            limit=limit,
        )
        await self.audit.record(
            action="patient.duplicates_viewed",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
        )
        await self.session.commit()
        return candidates

    async def merge_preview(
        self, *, actor: Actor, source_id: str, target_id: str
    ) -> MergePreview:
        source = await self.get_or_404(source_id)
        target = await self.get_or_404(target_id)
        blocker = merge_blockers(
            source_status=source.status,
            target_status=target.status,
            source_id=source.id,
            target_id=target.id,
        )
        if blocker:
            raise AppError(409, blocker)
        score, reasons = duplicate_score(
            last_name_a=source.last_name,
            first_name_a=source.first_name,
            birth_date_a=source.birth_date,
            fiscal_code_a=source.fiscal_code,
            last_name_b=target.last_name,
            first_name_b=target.first_name,
            birth_date_b=target.birth_date,
            fiscal_code_b=target.fiscal_code,
        )
        counts = await self.patients.child_counts(source.id)
        counts["target_identifiers"] = len(
            await self.patients.list_identifiers(target.id)
        )
        await self.audit.record(
            action="patient.merge_previewed",
            entity="patient",
            entity_id=source.id,
            patient_id=source.id,
            actor=actor,
            reason=f"target={target.id}",
        )
        await self.session.commit()
        return MergePreview(
            source=source,
            target=target,
            score=score,
            reasons=reasons,
            counts=counts,
            confirm_token=self.merge_token(source.id, target.id),
        )

    async def merge(
        self,
        *,
        actor: Actor,
        source_id: str,
        target_id: str,
        reason: str,
        confirm_token: str,
    ) -> PatientMerge:
        source = await self.get_or_404(source_id)
        target = await self.get_or_404(target_id)
        blocker = merge_blockers(
            source_status=source.status,
            target_status=target.status,
            source_id=source.id,
            target_id=target.id,
        )
        if blocker:
            raise AppError(409, blocker)
        if target.merged_into_id is not None:
            raise AppError(409, "patient.merge_target_already_merged")
        if len(reason.strip()) < 10:
            raise AppError(422, "patient.merge_reason_too_short", {"min_length": 10})
        expected = self.merge_token(source.id, target.id)
        if not hmac.compare_digest(expected, confirm_token or ""):
            raise AppError(422, "patient.merge_token_invalid")

        now = utcnow()
        moved: dict[str, list[str]] = {
            "identifiers": [],
            "alerts": [],
            "consents": [],
            "next_of_kin": [],
            "status": [],
        }
        voided: list[str] = []

        taken = {
            (identifier.kind, identifier.value_bidx)
            for identifier in await self.patients.list_identifiers(target.id)
        }
        for identifier in await self.patients.list_identifiers(source.id):
            if (identifier.kind, identifier.value_bidx) in taken:
                identifier.voided_at = now
                identifier.voided_by = actor.user_id
                identifier.void_reason = f"duplicato nella fusione verso {target.chart_number}"
                voided.append(identifier.id)
            else:
                identifier.patient_id = target.id
                moved["identifiers"].append(identifier.id)

        for alert in await self.patients.list_alerts(source.id):
            alert.patient_id = target.id
            moved["alerts"].append(alert.id)
        for consent in await self.patients.list_consents(source.id):
            consent.patient_id = target.id
            moved["consents"].append(consent.id)
        for kin in await self.patients.list_next_of_kin(source.id):
            kin.patient_id = target.id
            moved["next_of_kin"].append(kin.id)

        source_status = await self.patients.get_status(source.id)
        if source_status is not None:
            if await self.patients.get_status(target.id) is None:
                source_status.patient_id = target.id
                moved["status"].append(source_status.id)
            else:
                await self.patients.delete_status_rows(source.id)

        await self.session.flush()
        await _refresh_identifier_columns(self.patients, target)
        await _refresh_identifier_columns(self.patients, source)

        # I campi liberi non strutturati passano al target solo se vuoti: gli
        # identificatori sono invece righe spostate e restano reversibili.
        copied_fields: list[str] = []
        for field_name in ("phone", "email", "address", "allergies"):
            if not getattr(target, field_name) and getattr(source, field_name):
                setattr(target, field_name, getattr(source, field_name))
                copied_fields.append(field_name)

        score, _reasons = duplicate_score(
            last_name_a=source.last_name,
            first_name_a=source.first_name,
            birth_date_a=source.birth_date,
            fiscal_code_a=source.fiscal_code,
            last_name_b=target.last_name,
            first_name_b=target.first_name,
            birth_date_b=target.birth_date,
            fiscal_code_b=target.fiscal_code,
        )
        source.status = "MERGED"
        source.merged_into_id = target.id
        source.version += 1
        target.version += 1

        merge = PatientMerge(
            source_patient_id=source.id,
            target_patient_id=target.id,
            match_score=score,
            reason=reason.strip(),
            moved_ids_json=json.dumps(
                {
                    "moved": moved,
                    "voided_identifiers": voided,
                    "copied_fields": copied_fields,
                },
                sort_keys=True,
            ),
            executed_by=actor.user_id or "",
            executed_at=now,
        )
        await self.patients.add_merge(merge)
        await self.session.flush()
        await self.audit.record(
            action="patient.merged",
            entity="patient",
            entity_id=source.id,
            patient_id=target.id,
            actor=actor,
            reason=(
                f"source={source.chart_number} target={target.chart_number}: "
                f"{reason.strip()[:160]}"
            ),
            after_hash=_snapshot_hash(target),
        )
        await self.session.commit()
        return merge

    async def undo_merge(
        self, *, actor: Actor, merge_id: str, reason: str | None = None
    ) -> PatientMerge:
        merge = await self.patients.get_merge(merge_id)
        if merge is None:
            raise AppError(404, "patient.merge_not_found", {"id": merge_id})
        if merge.undone_at is not None:
            raise AppError(409, "patient.merge_already_undone")
        age_days = (utcnow() - merge.executed_at).total_seconds() / 86400
        if age_days > self.settings.patient_merge_undo_days:
            raise AppError(
                409,
                "patient.merge_undo_window_expired",
                {"days": self.settings.patient_merge_undo_days},
            )

        source = await self.get_or_404(merge.source_patient_id)
        target = await self.get_or_404(merge.target_patient_id)
        if source.status != "MERGED" or source.merged_into_id != target.id:
            raise AppError(409, "patient.merge_state_inconsistent")

        payload = json.loads(merge.moved_ids_json or "{}")
        moved = payload.get("moved", {})
        await self.patients.reassign(
            PatientIdentifier, moved.get("identifiers", []), source.id
        )
        await self.patients.reassign(PatientAlert, moved.get("alerts", []), source.id)
        await self.patients.reassign(PatientConsent, moved.get("consents", []), source.id)
        await self.patients.reassign(
            PatientNextOfKin, moved.get("next_of_kin", []), source.id
        )
        await self.patients.reassign(PatientStatus, moved.get("status", []), source.id)
        await self.session.flush()
        await _refresh_identifier_columns(self.patients, source)
        await _refresh_identifier_columns(self.patients, target)

        # I campi liberi copiati nella fusione tornano vuoti sul target solo
        # se nessuno li ha modificati nel frattempo.
        for field_name in payload.get("copied_fields", []):
            if getattr(target, field_name) == getattr(source, field_name):
                setattr(target, field_name, None)

        # Il flush qui è obbligatorio: libera sul target gli identificatori
        # prima che il sorgente torni ACTIVE, altrimenti l'indice unico
        # parziale vede due righe attive con lo stesso codice fiscale.
        await self.session.flush()

        source.status = "ACTIVE"
        source.merged_into_id = None
        source.version += 1
        target.version += 1
        merge.undone_at = utcnow()
        merge.undone_by = actor.user_id
        await self.session.flush()
        await self.audit.record(
            action="patient.merge_undone",
            entity="patient",
            entity_id=source.id,
            patient_id=source.id,
            actor=actor,
            reason=(reason or "").strip()[:200] or f"target={target.chart_number}",
        )
        await self.session.commit()
        return merge

    # -- GDPR -------------------------------------------------------------
    async def anonymize(
        self, *, actor: Actor, patient_id: str, reason: str
    ) -> Patient:
        patient = await self.get_or_404(patient_id)
        if patient.status == "ANONYMIZED":
            raise AppError(409, "patient.already_anonymized")
        if len(reason.strip()) < 10:
            raise AppError(422, "patient.anonymize_reason_too_short", {"min_length": 10})

        now = utcnow()
        before_hash = _snapshot_hash(patient)
        for identifier in await self.patients.list_identifiers(patient.id):
            identifier.voided_at = now
            identifier.voided_by = actor.user_id
            identifier.void_reason = "anonimizzazione GDPR"
        for alert in await self.patients.list_alerts(patient.id, active_only=True):
            alert.active_to = now
            alert.closed_by = actor.user_id
            alert.close_reason = "anonimizzazione GDPR"

        patient.last_name = "ANONIMO"
        patient.first_name = "ANONIMO"
        patient.aliases = None
        patient.search_normalized = "anonimo"
        patient.birth_date = None
        patient.birth_place = None
        patient.blood_group = None
        patient.nationality = None
        patient.sex = "U"
        patient.fiscal_code = None
        patient.health_card = None
        patient.stp_code = None
        patient.eni_code = None
        patient.phone = None
        patient.email = None
        patient.address = None
        patient.allergies = None
        patient.clinical_notes = None
        patient.is_provisional = False
        patient.provisional_code = None
        patient.identity_confirmed = False
        patient.status = "ANONYMIZED"
        patient.anonymized_at = now
        patient.version += 1
        await self.session.flush()
        await self.audit.record(
            action="gdpr.patient_anonymized",
            entity="patient",
            entity_id=patient.id,
            patient_id=patient.id,
            actor=actor,
            reason=reason.strip()[:400],
            before_hash=before_hash,
        )
        await self.session.commit()
        return patient

    # -- token e helper ---------------------------------------------------
    def merge_token(self, source_id: str, target_id: str) -> str:
        """Token di conferma deterministisco per la coppia sorgente/target."""
        master = base64.b64decode(self.settings.master_key.get_secret_value())
        key = derive_key(master, "merge-confirm")
        return hmac.new(
            key, f"{source_id}:{target_id}".encode(), hashlib.sha256
        ).hexdigest()[:32]

    async def _duplicate_candidates(
        self,
        *,
        last_name: str,
        first_name: str,
        birth_date: date | None,
        fiscal_code: str | None,
        exclude_id: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        found: dict[str, dict[str, Any]] = {}
        if fiscal_code:
            blind = get_encryptor().blind_index(fiscal_code)
            owner = await self.patients.find_by_fiscal_code(blind, exclude_id=exclude_id)
            if owner is not None:
                found[owner.id] = {
                    "id": owner.id,
                    "chart_number": owner.chart_number,
                    "last_name": owner.last_name,
                    "first_name": owner.first_name,
                    "birth_date": owner.birth_date.isoformat()
                    if owner.birth_date
                    else None,
                    "score": 100,
                    "reasons": ["fiscal_code"],
                }

        result = await self.search_backend.search(
            PatientSearchQuery(
                q=f"{last_name} {first_name}".strip() or first_name,
                limit=30,
            )
        )
        for candidate in result.items:
            if candidate.id == exclude_id or candidate.id in found:
                continue
            score, reasons = duplicate_score(
                last_name_a=last_name,
                first_name_a=first_name,
                birth_date_a=birth_date,
                fiscal_code_a=fiscal_code,
                last_name_b=candidate.last_name,
                first_name_b=candidate.first_name,
                birth_date_b=candidate.birth_date,
                fiscal_code_b=candidate.fiscal_code,
            )
            if score >= self.settings.patient_duplicate_score_threshold:
                found[candidate.id] = {
                    "id": candidate.id,
                    "chart_number": candidate.chart_number,
                    "last_name": candidate.last_name,
                    "first_name": candidate.first_name,
                    "birth_date": candidate.birth_date.isoformat()
                    if candidate.birth_date
                    else None,
                    "score": score,
                    "reasons": list(reasons),
                }
        ordered = sorted(found.values(), key=lambda item: item["score"], reverse=True)
        return ordered[:limit]

    async def _sync_identifier(
        self,
        *,
        patient: Patient,
        kind: str,
        value: Any,
        actor: Actor,
        valid_from: date | None = None,
        valid_to: date | None = None,
        issuer: str | None = None,
    ) -> PatientIdentifier | None:
        raw = str(value).strip() if value not in (None, "") else ""
        existing = next(
            (
                identifier
                for identifier in await self.patients.list_identifiers(patient.id)
                if identifier.kind == kind
            ),
            None,
        )
        if not raw:
            if existing is not None:
                existing.voided_at = utcnow()
                existing.voided_by = actor.user_id
                existing.void_reason = "identificatore rimosso"
                for field_name, field_kind in _IDENTIFIER_FIELDS.items():
                    if field_kind == kind:
                        setattr(patient, f"{field_name}_enc", None)
                        setattr(patient, f"{field_name}_bidx", None)
                await self.session.flush()
            return existing

        if not validate_identifier(kind, raw):
            raise AppError(
                422,
                "patient.identifier_invalid",
                {"kind": kind},
            )
        blind = get_encryptor().blind_index(raw)
        owner = await self.patients.find_identifier_owner(
            kind, blind, exclude_patient_id=patient.id
        )
        if owner is not None:
            raise AppError(409, "patient.identifier_taken", {"kind": kind})
        if kind == "FISCAL_CODE":
            other = await self.patients.find_by_fiscal_code(
                blind, exclude_id=patient.id
            )
            if other is not None:
                raise AppError(409, "patient.identifier_taken", {"kind": kind})

        if existing is not None and existing.value_bidx == blind:
            existing.value = raw
            _set_identifier_columns(patient, kind, raw)
            return existing
        if existing is not None:
            existing.voided_at = utcnow()
            existing.voided_by = actor.user_id
            existing.void_reason = "sostituito"
            # Il flush rende visibile la chiusura prima dell'INSERT: l'indice
            # unico parziale (kind, value_bidx) WHERE voided_at IS NULL non
            # deve vedere due righe attive nello stesso statement.
            await self.session.flush()
        identifier = await self._insert_identifier(
            patient=patient,
            kind=kind,
            value=raw,
            actor=actor,
            valid_from=valid_from,
            valid_to=valid_to,
            issuer=issuer,
        )
        _set_identifier_columns(patient, kind, raw)
        return identifier

    async def _insert_identifier(
        self,
        *,
        patient: Patient,
        kind: str,
        value: str,
        actor: Actor,
        valid_from: date | None = None,
        valid_to: date | None = None,
        issuer: str | None = None,
    ) -> PatientIdentifier:
        if not validate_identifier(kind, value):
            raise AppError(422, "patient.identifier_invalid", {"kind": kind})
        identifier = PatientIdentifier(
            patient_id=patient.id,
            kind=kind,
            valid_from=valid_from,
            valid_to=valid_to,
            issuer=issuer,
            created_by=actor.user_id or "",
        )
        identifier.value = normalize_identifier(value)
        owner = await self.patients.find_identifier_owner(
            kind, identifier.value_bidx, exclude_patient_id=patient.id
        )
        if owner is not None:
            raise AppError(409, "patient.identifier_taken", {"kind": kind})
        await self.patients.add_identifier(identifier)
        return identifier

    async def _create_alert(
        self, *, patient: Patient, payload: Mapping[str, Any], actor: Actor
    ) -> PatientAlert:
        kind = str(payload.get("kind") or "").upper()
        if kind not in enums.ALERT_KINDS:
            raise AppError(422, "patient.alert_kind_invalid", {"kind": kind})
        severity = str(payload.get("severity") or "MEDIUM").upper()
        if severity not in enums.ALERT_SEVERITIES:
            raise AppError(422, "patient.alert_severity_invalid", {"severity": severity})
        description = str(payload.get("description") or "").strip()
        if len(description) < 3:
            raise AppError(422, "patient.alert_description_required", {"min_length": 3})
        alert = PatientAlert(
            patient_id=patient.id,
            kind=kind,
            severity=severity,
            active_from=utcnow(),
            created_by=actor.user_id or "",
        )
        alert.description = description
        return await self.patients.add_alert(alert)

    async def _create_next_of_kin(
        self, *, patient: Patient, payload: Mapping[str, Any], actor: Actor
    ) -> PatientNextOfKin:
        full_name = str(payload.get("full_name") or "").strip()
        if len(full_name) < 2:
            raise AppError(422, "patient.next_of_kin_name_required", {"min_length": 2})
        kin = PatientNextOfKin(
            patient_id=patient.id,
            full_name=full_name,
            relationship=_optional_text(payload.get("relationship")),
            is_legal_guardian=bool(payload.get("is_legal_guardian", False)),
            created_by=actor.user_id or "",
        )
        kin.phone_enc = _optional_text(payload.get("phone"))
        return await self.patients.add_next_of_kin(kin)


# -- funzioni pure di supporto --------------------------------------------


def _required_text(data: Mapping[str, Any], key: str) -> str:
    value = str(data.get(key) or "").strip()
    if not value:
        raise AppError(422, "patient.name_required", {"field": key})
    return value


def _optional_text(value: Any) -> str | None:
    text = str(value).strip() if value not in (None, "") else ""
    return text or None


def _as_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise AppError(422, "patient.date_invalid", {"value": str(value)}) from exc


def _validate_birth_date(value: date | None) -> None:
    if value is not None and value > date.today():
        raise AppError(422, "patient.birth_date_future")


def _validate_sex(value: Any) -> str:
    sex = str(value or "U").upper()
    if sex not in enums.SEX_VALUES:
        raise AppError(422, "patient.sex_invalid", {"sex": sex})
    return sex


def _validate_blood_group(value: Any) -> str | None:
    if value in (None, ""):
        return None
    group = str(value).upper()
    if group not in enums.BLOOD_GROUPS:
        raise AppError(422, "patient.blood_group_invalid", {"blood_group": group})
    return group


def _validate_fiscal_code(value: Any) -> str | None:
    if value in (None, ""):
        return None
    code = normalize_fiscal_code(str(value))
    if not validate_fiscal_code(code):
        raise AppError(422, "patient.fiscal_code_invalid")
    return code


def _set_identifier_columns(patient: Patient, kind: str, value: Any) -> None:
    for field_name, field_kind in _IDENTIFIER_FIELDS.items():
        if field_kind == kind:
            setattr(patient, field_name, _optional_text(value))


def _ensure_editable(patient: Patient) -> None:
    if patient.status in ("MERGED", "ANONYMIZED"):
        raise AppError(409, "patient.record_not_editable", {"status": patient.status})


async def _refresh_identifier_columns(
    repository: PatientRepository, patient: Patient
) -> None:
    """Riallinea le colonne denormalizzate degli identificatori alle righe attive."""
    active = await repository.list_identifiers(patient.id)
    for field_name, kind in _IDENTIFIER_FIELDS.items():
        match = next(
            (identifier for identifier in active if identifier.kind == kind), None
        )
        setattr(patient, field_name, match.value if match is not None else None)


def _snapshot_hash(patient: Patient) -> str:
    """Hash dei campi non cifrati, usato come before/after nell'audit."""
    payload = {
        "id": patient.id,
        "chart_number": patient.chart_number,
        "last_name": patient.last_name,
        "first_name": patient.first_name,
        "birth_date": patient.birth_date.isoformat() if patient.birth_date else None,
        "sex": patient.sex,
        "status": patient.status,
        "version": patient.version,
        "identity_confirmed": patient.identity_confirmed,
        "merged_into_id": patient.merged_into_id,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def patient_age(patient: Patient) -> int | None:
    return age_years(patient.birth_date)
