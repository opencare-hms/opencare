# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audit log append-only con catena di hash."""

from __future__ import annotations

from sqlalchemy import Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from opencare.core.ids import new_ulid
from opencare.db.base import Base


class AuditChainHead(Base):
    """Riga unica (id=1) con l'ultimo hash committato della catena.

    Serializza gli scrittori: l'UPDATE con RETURNING acquisisce il lock di
    scrittura SQLite e restituisce l'hash visibile a chi ha committato per
    ultimo, evitando fork della catena in concorrenza.
    """

    __tablename__ = "audit_chain_head"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_patient", "patient_id", "occurred_at"),
        Index("ix_audit_actor", "actor_id", "occurred_at"),
        Index("ix_audit_entity", "entity", "entity_id"),
        Index("ix_audit_occurred", "occurred_at"),
        Index("ix_audit_action", "action"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    # Stringa ISO-8601 UTC con 'Z': la rappresentazione usata nell'hash è
    # esattamente quella persistita, quindi la verifica è deterministica.
    occurred_at: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(26))
    actor_role: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    patient_id: Mapped[str | None] = mapped_column(String(26))
    request_id: Mapped[str | None] = mapped_column(String(40))
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    reason: Mapped[str | None] = mapped_column(Text)
    break_glass_grant_id: Mapped[str | None] = mapped_column(String(26))
    before_hash: Mapped[str | None] = mapped_column(String(64))
    after_hash: Mapped[str | None] = mapped_column(String(64))
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)
