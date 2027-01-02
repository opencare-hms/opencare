# SPDX-License-Identifier: AGPL-3.0-or-later
"""Casi d'uso degli screening oncologici."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import naive_utc, utcnow
from opencare.db.models import ScreeningExclusion, ScreeningInvitation, ScreeningProgram
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.repositories.screening import ScreeningRepository
from opencare.services.audit import AuditService


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _as_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return naive_utc(value)
    return naive_utc(datetime.fromisoformat(str(value).replace("Z", "+00:00")))


def _birth_bounds(program: ScreeningProgram, today: date) -> tuple[date | None, date | None]:
    """Limiti di nascita (inclusi) che corrispondono alla fascia d'età del programma."""
    upper: date | None = None
    lower: date | None = None
    if program.age_min is not None:
        upper = today - timedelta(days=365 * program.age_min)
    if program.age_max is not None:
        lower = today - timedelta(days=365 * (program.age_max + 1) + 1)
    return lower, upper


class ScreeningService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.repo = ScreeningRepository(session)
        self.audit = AuditService(session)

    # -- programmi ----------------------------------------------------------
    async def programs(self, *, active_only: bool) -> list[dict[str, Any]]:
        return [self._program_out(row) for row in await self.repo.programs(active_only=active_only)]

    async def create_program(self, *, actor: Actor, data: Mapping[str, Any]) -> dict[str, Any]:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "screening.program_code_required")
        if await self.repo.program_by_code(code) is not None:
            raise AppError(409, "screening.program_exists", {"code": code})
        kind = str(data.get("kind") or "").upper()
        if kind not in enums.SCREENING_KINDS:
            raise AppError(422, "screening.kind_invalid", {"kind": kind})
        age_min = data.get("age_min")
        age_max = data.get("age_max")
        if age_min is not None and not (0 <= int(age_min) <= 120):
            raise AppError(422, "screening.age_invalid")
        if age_max is not None and not (1 <= int(age_max) <= 120):
            raise AppError(422, "screening.age_invalid")
        if age_min is not None and age_max is not None and int(age_max) <= int(age_min):
            raise AppError(422, "screening.age_range_invalid")
        target_sex = str(data.get("target_sex") or "").upper() or None
        if target_sex is not None and target_sex not in ("M", "F"):
            raise AppError(422, "screening.target_sex_invalid")
        interval = int(data.get("interval_months") or 24)
        if not (1 <= interval <= 120):
            raise AppError(422, "screening.interval_invalid")
        program = ScreeningProgram(
            id=new_ulid(),
            code=code,
            name=str(data.get("name") or code),
            kind=kind,
            target_sex=target_sex,
            age_min=int(age_min) if age_min is not None else None,
            age_max=int(age_max) if age_max is not None else None,
            interval_months=interval,
            active=bool(data.get("active", True)),
        )
        await self.repo.add_program(program)
        await self.session.flush()
        await self.audit.record(
            action="screening.program_created",
            entity="screening_program",
            entity_id=program.id,
            actor=actor,
            reason=f"{code} {kind}",
        )
        await self.session.commit()
        return self._program_out(program)

    async def program_detail(self, program_id: str) -> dict[str, Any]:
        program = await self._program(program_id)
        today = utcnow().date()
        lower, upper = _birth_bounds(program, today)
        target = await self.repo.count_target(
            sex=program.target_sex, birth_from=lower, birth_to=upper
        )
        view = self._program_out(program)
        view["target_population"] = target
        return view

    # -- inviti -------------------------------------------------------------
    async def generate_invitations(
        self, *, actor: Actor, program_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        program = await self._program(program_id)
        if not program.active:
            raise AppError(409, "screening.program_inactive")
        today = utcnow().date()
        lower, upper = _birth_bounds(program, today)
        max_new = int(data.get("max_new") or 100)
        if not (1 <= max_new <= 1000):
            raise AppError(422, "screening.max_new_invalid")
        candidates = await self.repo.target_patients(
            sex=program.target_sex, birth_from=lower, birth_to=upper, limit=None
        )
        created = 0
        skipped = 0
        for patient in candidates:
            if created >= max_new:
                break
            if await self.repo.active_exclusion(program.id, patient.id, today) is not None:
                skipped += 1
                continue
            if await self.repo.open_invitation(program.id, patient.id) is not None:
                continue
            last = await self.repo.last_invitation(program.id, patient.id)
            if last is not None:
                threshold = today - timedelta(days=30 * program.interval_months)
                if last.scheduled_on > threshold:
                    continue
            invitation = ScreeningInvitation(
                id=new_ulid(),
                program_id=program.id,
                patient_id=patient.id,
                invitation_type="ROUTINE",
                status="PLANNED",
                scheduled_on=today,
                created_by=actor.user_id or "",
            )
            await self.repo.add_invitation(invitation)
            created += 1
        await self.session.flush()
        await self.audit.record(
            action="screening.invitations_generated",
            entity="screening_program",
            entity_id=program.id,
            actor=actor,
            reason=f"creati={created} esclusi={skipped}",
        )
        await self.session.commit()
        return {"program_id": program.id, "created": created, "skipped_excluded": skipped}

    async def invitations(
        self,
        *,
        program_id: str | None,
        status: str | None,
        patient_id: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        rows = await self.repo.invitations(
            program_id=program_id, status=status, patient_id=patient_id, limit=limit
        )
        return [self._invitation_out(invitation, patient) for invitation, patient in rows]

    async def invitation_detail(self, invitation_id: str) -> dict[str, Any]:
        invitation = await self._invitation(invitation_id)
        patient = await self.repo.patient(invitation.patient_id)
        view = self._invitation_out(invitation, patient)
        program = await self.repo.program(invitation.program_id)
        view["program_code"] = program.code if program else None
        view["program_name"] = program.name if program else None
        return view

    async def send_invitation(self, *, actor: Actor, invitation_id: str) -> dict[str, Any]:
        invitation = await self._invitation(invitation_id)
        if invitation.status != "PLANNED":
            raise AppError(409, "screening.invitation_not_planned", {"status": invitation.status})
        invitation.status = "SENT"
        invitation.sent_on = utcnow().date()
        await self._after_invitation_change(actor, invitation, "screening.invitation_sent")
        return await self.invitation_detail(invitation.id)

    async def remind_invitation(self, *, actor: Actor, invitation_id: str) -> dict[str, Any]:
        invitation = await self._invitation(invitation_id)
        if invitation.status != "SENT":
            raise AppError(409, "screening.invitation_not_sent", {"status": invitation.status})
        invitation.remind_count = (invitation.remind_count or 0) + 1
        invitation.last_reminder_on = utcnow().date()
        await self._after_invitation_change(
            actor,
            invitation,
            "screening.invitation_reminded",
            reason=f"n={invitation.remind_count}",
        )
        return await self.invitation_detail(invitation.id)

    async def book_invitation(
        self, *, actor: Actor, invitation_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        invitation = await self._invitation(invitation_id)
        if invitation.status not in ("PLANNED", "SENT"):
            raise AppError(409, "screening.invitation_not_bookable", {"status": invitation.status})
        appointment_at = _as_datetime(data.get("appointment_at"))
        if appointment_at is None:
            raise AppError(422, "screening.appointment_required")
        invitation.status = "BOOKED"
        invitation.appointment_at = appointment_at
        if invitation.sent_on is None:
            invitation.sent_on = utcnow().date()
        await self._after_invitation_change(
            actor, invitation, "screening.invitation_booked", reason=appointment_at.isoformat()
        )
        return await self.invitation_detail(invitation.id)

    async def record_outcome(
        self, *, actor: Actor, invitation_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        invitation = await self._invitation(invitation_id)
        if invitation.status in ("PERFORMED", "REFUSED", "NO_SHOW", "CLOSED"):
            raise AppError(409, "screening.invitation_closed", {"status": invitation.status})
        outcome = str(data.get("outcome") or "").upper()
        if outcome not in enums.SCREENING_OUTCOMES:
            raise AppError(422, "screening.outcome_invalid", {"outcome": outcome})
        performed_on = _as_date(data.get("performed_on")) or utcnow().date()
        if performed_on > utcnow().date():
            raise AppError(422, "screening.date_in_future")
        invitation.performed_on = performed_on
        invitation.outcome = outcome
        if data.get("notes") is not None:
            invitation.notes_enc = data.get("notes")
        if outcome == "REFUSED":
            invitation.status = "REFUSED"
            invitation.closed_at = utcnow()
        elif outcome == "NO_SHOW":
            invitation.status = "NO_SHOW"
            invitation.closed_at = utcnow()
        elif outcome == "POSITIVE":
            invitation.status = "PERFORMED"
            invitation.second_level_required = True
            invitation.closed_at = None
        else:
            invitation.status = "PERFORMED"
            invitation.second_level_required = False
            invitation.closed_at = utcnow()
        await self._after_invitation_change(
            actor, invitation, "screening.outcome_recorded", reason=outcome
        )
        return await self.invitation_detail(invitation.id)

    async def record_second_level(
        self, *, actor: Actor, invitation_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        invitation = await self._invitation(invitation_id)
        if not invitation.second_level_required:
            raise AppError(409, "screening.second_level_not_required")
        if invitation.second_level_outcome is not None:
            raise AppError(409, "screening.second_level_already_recorded")
        outcome = str(data.get("outcome") or "").upper()
        if outcome not in enums.SCREENING_SECOND_LEVEL_OUTCOMES:
            raise AppError(422, "screening.second_level_outcome_invalid", {"outcome": outcome})
        on_date = _as_date(data.get("on")) or utcnow().date()
        if on_date > utcnow().date():
            raise AppError(422, "screening.date_in_future")
        invitation.second_level_on = on_date
        invitation.second_level_outcome = outcome
        invitation.status = "CLOSED"
        invitation.closed_at = utcnow()
        await self._after_invitation_change(
            actor, invitation, "screening.second_level_recorded", reason=outcome
        )
        return await self.invitation_detail(invitation.id)

    # -- esclusioni ---------------------------------------------------------
    async def create_exclusion(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        program = await self._program(str(data.get("program_id") or ""))
        patient = await self.repo.patient(str(data.get("patient_id") or ""))
        if patient is None:
            raise AppError(404, "patient.not_found")
        kind = str(data.get("kind") or "TEMPORARY").upper()
        if kind not in enums.SCREENING_EXCLUSION_KINDS:
            raise AppError(422, "screening.exclusion_kind_invalid", {"kind": kind})
        starts_on = _as_date(data.get("starts_on")) or utcnow().date()
        ends_on = _as_date(data.get("ends_on"))
        if kind == "TEMPORARY":
            if ends_on is None:
                raise AppError(422, "screening.exclusion_end_required")
            if ends_on <= starts_on:
                raise AppError(422, "screening.exclusion_dates_invalid")
        elif ends_on is not None:
            raise AppError(422, "screening.exclusion_permanent_no_end")
        if await self.repo.active_exclusion(program.id, patient.id, starts_on) is not None:
            raise AppError(409, "screening.exclusion_already_active", {"patient_id": patient.id})
        exclusion = ScreeningExclusion(
            id=new_ulid(),
            program_id=program.id,
            patient_id=patient.id,
            kind=kind,
            reason_enc=data.get("reason"),
            starts_on=starts_on,
            ends_on=ends_on,
            created_by=actor.user_id or "",
        )
        await self.repo.add_exclusion(exclusion)
        await self.session.flush()
        await self.audit.record(
            action="screening.exclusion_created",
            entity="screening_exclusion",
            entity_id=exclusion.id,
            patient_id=patient.id,
            actor=actor,
            reason=f"{program.code} {kind} fino={ends_on.isoformat() if ends_on else 'sempre'}",
        )
        await self.session.commit()
        return self._exclusion_out(exclusion, patient)

    async def exclusions(
        self,
        *,
        program_id: str | None,
        patient_id: str | None,
        active_only: bool,
        limit: int,
    ) -> list[dict[str, Any]]:
        rows = await self.repo.exclusions(
            program_id=program_id,
            patient_id=patient_id,
            active_on=utcnow().date() if active_only else None,
            limit=limit,
        )
        return [self._exclusion_out(exclusion, patient) for exclusion, patient in rows]

    # -- indicatori ---------------------------------------------------------
    async def indicators(self, program_id: str) -> dict[str, Any]:
        program = await self._program(program_id)
        today = utcnow().date()
        lower, upper = _birth_bounds(program, today)
        target = await self.repo.count_target(
            sex=program.target_sex, birth_from=lower, birth_to=upper
        )
        statuses = await self.repo.status_values(program.id)
        outcomes = await self.repo.outcome_values(program.id)
        second_required, second_done = await self.repo.second_level_counts(program.id)
        invitations_total = sum(statuses.values())
        sent = (
            statuses.get("SENT", 0)
            + statuses.get("BOOKED", 0)
            + statuses.get("PERFORMED", 0)
            + statuses.get("REFUSED", 0)
            + statuses.get("NO_SHOW", 0)
            + statuses.get("CLOSED", 0)
        )
        performed = statuses.get("PERFORMED", 0) + statuses.get("CLOSED", 0)
        adherence = round(performed / sent * 100, 1) if sent else 0.0
        extension = round(invitations_total / target * 100, 1) if target else 0.0
        return {
            "program_id": program.id,
            "program_code": program.code,
            "program_name": program.name,
            "target_population": target,
            "invitations_total": invitations_total,
            "invitations_sent": sent,
            "invitations_planned": statuses.get("PLANNED", 0),
            "performed": performed,
            "refused": outcomes.get("REFUSED", 0),
            "no_show": outcomes.get("NO_SHOW", 0),
            "negative": outcomes.get("NEGATIVE", 0),
            "positive": outcomes.get("POSITIVE", 0),
            "inadequate": outcomes.get("INADEQUATE", 0),
            "second_level_required": second_required,
            "second_level_done": second_done,
            "extension_percent": extension,
            "adherence_percent": adherence,
        }

    # -- helper -------------------------------------------------------------
    async def _program(self, program_id: str) -> ScreeningProgram:
        program = await self.repo.program(program_id)
        if program is None:
            raise AppError(404, "screening.program_not_found")
        return program

    async def _invitation(self, invitation_id: str) -> ScreeningInvitation:
        invitation = await self.repo.invitation(invitation_id)
        if invitation is None:
            raise AppError(404, "screening.invitation_not_found")
        return invitation

    async def _after_invitation_change(
        self, actor: Actor, invitation: ScreeningInvitation, action: str, reason: str | None = None
    ) -> None:
        await self.session.flush()
        await self.audit.record(
            action=action,
            entity="screening_invitation",
            entity_id=invitation.id,
            patient_id=invitation.patient_id,
            actor=actor,
            reason=reason,
        )
        await self.session.commit()

    def _program_out(self, program: ScreeningProgram) -> dict[str, Any]:
        return {
            "id": program.id,
            "code": program.code,
            "name": program.name,
            "kind": program.kind,
            "target_sex": program.target_sex,
            "age_min": program.age_min,
            "age_max": program.age_max,
            "interval_months": program.interval_months,
            "active": program.active,
            "created_at": program.created_at,
        }

    def _invitation_out(self, invitation: ScreeningInvitation, patient: Any) -> dict[str, Any]:
        return {
            "id": invitation.id,
            "program_id": invitation.program_id,
            "patient_id": invitation.patient_id,
            "chart_number": patient.chart_number if patient else None,
            "last_name": patient.last_name if patient else None,
            "first_name": patient.first_name if patient else None,
            "birth_date": patient.birth_date if patient else None,
            "sex": patient.sex if patient else None,
            "invitation_type": invitation.invitation_type,
            "status": invitation.status,
            "scheduled_on": invitation.scheduled_on,
            "sent_on": invitation.sent_on,
            "last_reminder_on": invitation.last_reminder_on,
            "remind_count": invitation.remind_count,
            "appointment_at": invitation.appointment_at,
            "performed_on": invitation.performed_on,
            "outcome": invitation.outcome,
            "second_level_required": invitation.second_level_required,
            "second_level_on": invitation.second_level_on,
            "second_level_outcome": invitation.second_level_outcome,
            "notes": invitation.notes_enc,
            "closed_at": invitation.closed_at,
        }

    def _exclusion_out(self, exclusion: ScreeningExclusion, patient: Any) -> dict[str, Any]:
        today = utcnow().date()
        active = exclusion.starts_on <= today and (
            exclusion.ends_on is None or exclusion.ends_on >= today
        )
        return {
            "id": exclusion.id,
            "program_id": exclusion.program_id,
            "patient_id": exclusion.patient_id,
            "chart_number": patient.chart_number if patient else None,
            "last_name": patient.last_name if patient else None,
            "first_name": patient.first_name if patient else None,
            "kind": exclusion.kind,
            "reason": exclusion.reason_enc,
            "starts_on": exclusion.starts_on,
            "ends_on": exclusion.ends_on,
            "active": active,
            "created_at": exclusion.created_at,
        }


__all__ = ["ScreeningService"]
