# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli del dominio configurazione/struttura (migrazione 0001_core)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from opencare.core.ids import new_ulid
from opencare.db.base import Base, TimestampMixin


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    legal_name: Mapped[str | None] = mapped_column(String(200))
    tax_code: Mapped[str | None] = mapped_column(String(32))
    address: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64))
    logo_path: Mapped[str | None] = mapped_column(String(255))
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Rome", nullable=False)
    default_locale: Mapped[str] = mapped_column(String(8), default="it", nullable=False)

    departments: Mapped[list[Department]] = relationship(
        back_populates="organization", lazy="selectin"
    )
    parameters: Mapped[list[ConfigParameter]] = relationship(
        back_populates="organization", lazy="selectin"
    )


class Department(Base, TimestampMixin):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_departments_org_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    is_er: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_operating_theatre: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    beds_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="departments")
    rooms: Mapped[list[Room]] = relationship(back_populates="department", lazy="selectin")


class Room(Base, TimestampMixin):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("department_id", "code", name="uq_rooms_department_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    department_id: Mapped[str] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    department: Mapped[Department] = relationship(back_populates="rooms")
    beds: Mapped[list[Bed]] = relationship(back_populates="room", lazy="selectin")


class Bed(Base, TimestampMixin):
    __tablename__ = "beds"
    __table_args__ = (UniqueConstraint("room_id", "code", name="uq_beds_room_code"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    room_id: Mapped[str] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="FREE", nullable=False, index=True)
    isolation_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    block_reason: Mapped[str | None] = mapped_column(Text)
    blocked_at: Mapped[datetime | None] = mapped_column(DateTime)
    blocked_by: Mapped[str | None] = mapped_column(String(26))

    room: Mapped[Room] = relationship(back_populates="beds")


class ConfigParameter(Base, TimestampMixin):
    __tablename__ = "config_parameters"
    __table_args__ = (
        UniqueConstraint("organization_id", "key", name="uq_config_parameters_org_key"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(120), nullable=False)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    value_type: Mapped[str] = mapped_column(String(24), default="string", nullable=False)
    description_key: Mapped[str | None] = mapped_column(String(160))

    organization: Mapped[Organization] = relationship(back_populates="parameters")
