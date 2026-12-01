# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli del dominio paziente (migrazione 0002_patients).

Copre anagrafica, identificatori, allerte, consensi, contatti, stato
generale con storico e fusioni. I campi T3 (identificatori, contatti, note
cliniche) sono cifrati per colonna; la ricerca esatta usa il blind index
HMAC, quella per nome usa ``search_normalized`` e FTS5 trigram.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.crypto import get_encryptor
from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.base import Base, TimestampMixin
from opencare.db.types import EncryptedString
from opencare.domain import enums


class Patient(Base, TimestampMixin):
    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint(enums.sql_in("status", enums.PATIENT_STATUSES), name="status"),
        CheckConstraint(enums.sql_in("sex", enums.SEX_VALUES), name="sex"),
        CheckConstraint(enums.sql_in("blood_group", enums.BLOOD_GROUPS), name="blood_group"),
        CheckConstraint(
            "status <> 'MERGED' OR merged_into_id IS NOT NULL", name="merged_target"
        ),
        CheckConstraint(
            "is_provisional = 0 OR provisional_code IS NOT NULL",
            name="provisional_code",
        ),
        Index("ix_patients_search_normalized", "search_normalized"),
        Index("ix_patients_birth_date", "birth_date"),
        Index("ux_patients_chart_number", "chart_number", unique=True),
        Index(
            "ux_patients_fiscal_code_bidx",
            "fiscal_code_bidx",
            unique=True,
            sqlite_where=text(
                "fiscal_code_bidx IS NOT NULL AND status <> 'MERGED'"
            ),
        ),
        Index(
            "ux_patients_provisional_code",
            "provisional_code",
            unique=True,
            sqlite_where=text("provisional_code IS NOT NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    chart_number: Mapped[str] = mapped_column(String(32), nullable=False)
    last_name: Mapped[str] = mapped_column(String(120), nullable=False)
    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    aliases: Mapped[str | None] = mapped_column(Text)
    search_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date)
    birth_place: Mapped[str | None] = mapped_column(String(120))
    sex: Mapped[str] = mapped_column(String(1), default="U", nullable=False)
    blood_group: Mapped[str | None] = mapped_column(String(8))
    nationality: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(
        String(16), default="ACTIVE", nullable=False, index=True
    )
    identity_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    is_provisional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provisional_code: Mapped[str | None] = mapped_column(String(32))

    fiscal_code_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="patients.fiscal_code")
    )
    fiscal_code_bidx: Mapped[str | None] = mapped_column(String(64))
    health_card_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="patients.health_card")
    )
    health_card_bidx: Mapped[str | None] = mapped_column(String(64))
    stp_code_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patients.stp_code"))
    stp_code_bidx: Mapped[str | None] = mapped_column(String(64))
    eni_code_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patients.eni_code"))
    eni_code_bidx: Mapped[str | None] = mapped_column(String(64))
    phone_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patients.phone"))
    phone_bidx: Mapped[str | None] = mapped_column(String(64))
    email_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patients.email"))
    address_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patients.address"))
    allergies_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="patients.allergies")
    )
    clinical_notes_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="patients.clinical_notes")
    )

    merged_into_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT")
    )
    anonymized_at: Mapped[datetime | None] = mapped_column(DateTime)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    # -- campi cifrati: proprietà che mantengono allineato il blind index ---
    def _set_encrypted(self, field: str, value: str | None, *, email: bool = False) -> None:
        normalized = (value or "").strip() or None
        setattr(self, f"{field}_enc", normalized)
        blind = None
        if normalized:
            encryptor = get_encryptor()
            blind = (
                encryptor.blind_index_email(normalized)
                if email
                else encryptor.blind_index(normalized)
            )
        setattr(self, f"{field}_bidx", blind)

    @property
    def fiscal_code(self) -> str | None:
        return self.fiscal_code_enc

    @fiscal_code.setter
    def fiscal_code(self, value: str | None) -> None:
        self._set_encrypted("fiscal_code", value)

    @property
    def health_card(self) -> str | None:
        return self.health_card_enc

    @health_card.setter
    def health_card(self, value: str | None) -> None:
        self._set_encrypted("health_card", value)

    @property
    def stp_code(self) -> str | None:
        return self.stp_code_enc

    @stp_code.setter
    def stp_code(self, value: str | None) -> None:
        self._set_encrypted("stp_code", value)

    @property
    def eni_code(self) -> str | None:
        return self.eni_code_enc

    @eni_code.setter
    def eni_code(self, value: str | None) -> None:
        self._set_encrypted("eni_code", value)

    @property
    def phone(self) -> str | None:
        return self.phone_enc

    @phone.setter
    def phone(self, value: str | None) -> None:
        self._set_encrypted("phone", value)

    @property
    def email(self) -> str | None:
        return self.email_enc

    @email.setter
    def email(self, value: str | None) -> None:
        self._set_encrypted("email", value, email=True)

    @property
    def address(self) -> str | None:
        return self.address_enc

    @address.setter
    def address(self, value: str | None) -> None:
        self.address_enc = (value or "").strip() or None

    @property
    def allergies(self) -> str | None:
        return self.allergies_enc

    @allergies.setter
    def allergies(self, value: str | None) -> None:
        self.allergies_enc = (value or "").strip() or None

    @property
    def clinical_notes(self) -> str | None:
        return self.clinical_notes_enc

    @clinical_notes.setter
    def clinical_notes(self, value: str | None) -> None:
        self.clinical_notes_enc = (value or "").strip() or None


class SequenceCounter(Base, TimestampMixin):
    """Contatore progressivo per anno (numeri cartella, codici provvisori).

    Tabella tecnica, non prevista dal modello ER della Fase 0: ``UPDATE ...
    RETURNING`` all'interno di ``BEGIN IMMEDIATE`` garantisce numeri senza
    buchi e senza corse tra scrittori, come per la testa della catena di audit.
    """

    __tablename__ = "sequence_counters"
    __table_args__ = (
        UniqueConstraint("scope", "year", name="uq_sequence_counters_scope_year"),
        CheckConstraint(enums.sql_in("scope", enums.SEQUENCE_SCOPES), name="scope"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    next_value: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    prefix: Mapped[str] = mapped_column(String(16), nullable=False)


class PatientIdentifier(Base, TimestampMixin):
    __tablename__ = "patient_identifiers"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.IDENTIFIER_KINDS), name="kind"),
        Index(
            "ux_patient_identifiers_value",
            "kind",
            "value_bidx",
            unique=True,
            sqlite_where=text("voided_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    value_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="patient_identifiers.value"), nullable=False
    )
    value_bidx: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    issuer: Mapped[str | None] = mapped_column(String(120))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime)
    voided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    void_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    @property
    def value(self) -> str:
        return self.value_enc

    @value.setter
    def value(self, raw: str) -> None:
        self.value_enc = raw
        self.value_bidx = get_encryptor().blind_index(raw)


class PatientAlert(Base, TimestampMixin):
    __tablename__ = "patient_alerts"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.ALERT_KINDS), name="kind"),
        CheckConstraint(
            enums.sql_in("severity", enums.ALERT_SEVERITIES), name="severity"
        ),
        Index("ix_patient_alerts_patient_active", "patient_id", "active_to"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="MEDIUM", nullable=False)
    description_enc: Mapped[str] = mapped_column(
        EncryptedString(aad="patient_alerts.description"), nullable=False
    )
    active_from: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    active_to: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    closed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    close_reason: Mapped[str | None] = mapped_column(Text)

    @property
    def description(self) -> str:
        return self.description_enc

    @description.setter
    def description(self, value: str) -> None:
        self.description_enc = value


class PatientConsent(Base, TimestampMixin):
    __tablename__ = "patient_consents"
    __table_args__ = (
        CheckConstraint(enums.sql_in("kind", enums.CONSENT_KINDS), name="kind"),
        Index("ix_patient_consents_patient_kind", "patient_id", "kind"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    version: Mapped[str | None] = mapped_column(String(24))
    # I riferimenti a modelli e documenti diventano FK nelle fasi 6–8.
    template_id: Mapped[str | None] = mapped_column(String(26))
    document_id: Mapped[str | None] = mapped_column(String(26))
    granted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    recorded_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patient_consents.notes"))


class PatientNextOfKin(Base, TimestampMixin):
    __tablename__ = "patient_next_of_kin"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(64))
    phone_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="patient_next_of_kin.phone"))
    is_legal_guardian: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class PatientStatus(Base, TimestampMixin):
    """Proiezione corrente del luogo del paziente (una riga per paziente)."""

    __tablename__ = "patient_status"
    __table_args__ = (
        CheckConstraint(enums.sql_in("location_type", enums.LOCATION_TYPES), name="location"),
        CheckConstraint(
            enums.sql_in("clinical_condition", enums.CLINICAL_CONDITIONS),
            name="clinical_condition",
        ),
        UniqueConstraint("patient_id", name="uq_patient_status_patient"),
        Index("ix_patient_status_location", "location_type", "department_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_type: Mapped[str] = mapped_column(String(32), default="NONE", nullable=False)
    encounter_id: Mapped[str | None] = mapped_column(String(26))
    er_access_id: Mapped[str | None] = mapped_column(String(26))
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    room_id: Mapped[str | None] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    bed_id: Mapped[str | None] = mapped_column(ForeignKey("beds.id", ondelete="RESTRICT"))
    clinical_condition: Mapped[str] = mapped_column(
        String(16), default="STABLE", nullable=False
    )
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class PatientStatusHistory(Base):
    """Storico del luogo del paziente: append-only (trigger in migrazione)."""

    __tablename__ = "patient_status_history"
    __table_args__ = (
        CheckConstraint(enums.sql_in("location_type", enums.LOCATION_TYPES), name="location"),
        CheckConstraint(
            enums.sql_in("clinical_condition", enums.CLINICAL_CONDITIONS),
            name="clinical_condition",
        ),
        Index("ix_patient_status_history_patient", "patient_id", "from_at"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False
    )
    location_type: Mapped[str] = mapped_column(String(32), nullable=False)
    encounter_id: Mapped[str | None] = mapped_column(String(26))
    department_id: Mapped[str | None] = mapped_column(String(26))
    bed_id: Mapped[str | None] = mapped_column(String(26))
    clinical_condition: Mapped[str] = mapped_column(String(16), nullable=False)
    source_event: Mapped[str] = mapped_column(String(64), nullable=False)
    from_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    to_at: Mapped[datetime | None] = mapped_column(DateTime)
    actor_id: Mapped[str | None] = mapped_column(String(26))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class PatientMerge(Base, TimestampMixin):
    __tablename__ = "patient_merges"
    __table_args__ = (
        CheckConstraint("source_patient_id <> target_patient_id", name="distinct_patients"),
        Index("ix_patient_merges_source", "source_patient_id"),
        Index("ix_patient_merges_target", "target_patient_id"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    source_patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    target_patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    match_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    moved_ids_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    executed_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    executed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime)
    undone_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
