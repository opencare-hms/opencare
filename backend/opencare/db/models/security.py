# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modelli di autenticazione, autorizzazione e break-the-glass."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from opencare.core.crypto import get_encryptor
from opencare.core.ids import new_ulid
from opencare.db.base import Base, TimestampMixin
from opencare.db.models.organization import Department, Organization
from opencare.db.types import EncryptedString

user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", String(26), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", String(26), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", String(26), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "permission_id",
        String(26),
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

user_departments = Table(
    "user_departments",
    Base.metadata,
    Column("user_id", String(26), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "department_id",
        String(26),
        ForeignKey("departments.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("is_primary", Boolean, default=False, nullable=False),
)


class Role(Base, TimestampMixin):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name_key: Mapped[str] = mapped_column(String(120), nullable=False)
    description_key: Mapped[str | None] = mapped_column(String(160))
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    permissions: Mapped[list[Permission]] = relationship(
        secondary=role_permissions, lazy="selectin"
    )
    users: Mapped[list[User]] = relationship(secondary=user_roles, back_populates="roles")


class Permission(Base, TimestampMixin):
    __tablename__ = "permissions"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description_key: Mapped[str | None] = mapped_column(String(160))
    module: Mapped[str] = mapped_column(String(32), nullable=False, index=True)


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("organization_id", "username", name="uq_users_org_username"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    professional_role: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)

    email_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="users.email"))
    email_bidx: Mapped[str | None] = mapped_column(String(64), index=True)
    phone_enc: Mapped[str | None] = mapped_column(EncryptedString(aad="users.phone"))
    phone_bidx: Mapped[str | None] = mapped_column(String(64), index=True)
    license_number_enc: Mapped[str | None] = mapped_column(
        EncryptedString(aad="users.license_number")
    )
    license_number_bidx: Mapped[str | None] = mapped_column(String(64))

    organization: Mapped[Organization] = relationship(lazy="selectin")
    roles: Mapped[list[Role]] = relationship(
        secondary=user_roles, back_populates="users", lazy="selectin"
    )
    departments: Mapped[list[Department]] = relationship(
        secondary=user_departments, lazy="selectin"
    )

    # -- campi cifrati: proprietà comode che aggiornano anche il blind index --
    @property
    def email(self) -> str | None:
        return self.email_enc

    @email.setter
    def email(self, value: str | None) -> None:
        self.email_enc = value or None
        self.email_bidx = get_encryptor().blind_index_email(value) if value else None

    @property
    def phone(self) -> str | None:
        return self.phone_enc

    @phone.setter
    def phone(self, value: str | None) -> None:
        self.phone_enc = value or None
        self.phone_bidx = get_encryptor().blind_index(value) if value else None

    @property
    def license_number(self) -> str | None:
        return self.license_number_enc

    @license_number.setter
    def license_number(self, value: str | None) -> None:
        self.license_number_enc = value or None
        self.license_number_bidx = get_encryptor().blind_index(value) if value else None


class UserSession(Base, TimestampMixin):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(26), nullable=False, index=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    revoked_reason: Mapped[str | None] = mapped_column(String(32))
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))

    user: Mapped[User] = relationship(lazy="selectin")


class BreakGlassGrant(Base, TimestampMixin):
    __tablename__ = "break_glass_grants"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_ulid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # FK verso patients rinviata alla Fase 4 (con i controlli di esistenza e
    # visibilità del paziente): le concessioni della Fase 1 possono riferirsi a
    # ID non ancora presenti e il service valida oggi il formato ULID.
    patient_id: Mapped[str] = mapped_column(String(26), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(String(32), default="patient", nullable=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))

    user: Mapped[User] = relationship(lazy="selectin")
