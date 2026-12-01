# SPDX-License-Identifier: AGPL-3.0-or-later
"""Amministrazione: configurazione, ruoli, codici, backup e informazioni."""

from __future__ import annotations

import base64
import hashlib
import json
import platform
import shutil
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare import __version__
from opencare.core.config import Settings
from opencare.core.crypto import get_encryptor
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.timeutil import utcnow
from opencare.db.models import (
    Bed,
    ConfigParameter,
    Department,
    Diagnosis,
    DischargeType,
    Organization,
    Permission,
    Role,
    Room,
)
from opencare.domain import enums
from opencare.domain.actor import Actor
from opencare.services.audit import AuditService

_DEPT_FIELDS = (
    "id",
    "code",
    "name",
    "kind",
    "is_er",
    "is_operating_theatre",
    "beds_count",
    "active",
)


class AdminConfigService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.audit = AuditService(session)

    async def _organization(self) -> Organization:
        org = await self.session.scalar(select(Organization).limit(1))
        if org is None:
            raise AppError(404, "admin.organization_not_found")
        return org

    def _view(self, row: Any, fields: tuple[str, ...]) -> dict[str, Any]:
        return {field: getattr(row, field) for field in fields}

    # -- reparti / stanze / letti ----------------------------------------
    async def departments(self) -> list[dict[str, Any]]:
        rows = (
            await self.session.scalars(
                select(Department).order_by(Department.name)
            )
        ).all()
        return [
            self._view(
                row,
                _DEPT_FIELDS,
            )
            for row in rows
        ]

    async def create_department(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        org = await self._organization()
        code = str(data.get("code") or "").strip().upper()
        name = str(data.get("name") or "").strip()
        if not code or len(name) < 2:
            raise AppError(422, "admin.department_fields_required")
        exists = await self.session.scalar(
            select(Department).where(
                Department.organization_id == org.id, Department.code == code
            )
        )
        if exists is not None:
            raise AppError(409, "admin.department_exists", {"code": code})
        row = Department(
            id=new_ulid(),
            organization_id=org.id,
            code=code,
            name=name,
            kind=str(data.get("kind") or "DEGENZA").upper(),
            is_er=bool(data.get("is_er", False)),
            is_operating_theatre=bool(data.get("is_operating_theatre", False)),
            beds_count=int(data.get("beds_count") or 0),
            active=bool(data.get("active", True)),
        )
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="admin.department_created",
            entity="department",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return self._view(
            row, _DEPT_FIELDS
        )

    async def update_department(
        self, *, actor: Actor, department_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        row = await self.session.get(Department, department_id)
        if row is None:
            raise AppError(404, "admin.department_not_found")
        for field in ("name", "kind"):
            if data.get(field):
                setattr(row, field, str(data[field]))
        for field in ("is_er", "is_operating_theatre", "active"):
            if data.get(field) is not None:
                setattr(row, field, bool(data[field]))
        if data.get("beds_count") is not None:
            row.beds_count = int(data["beds_count"])
        await self.session.flush()
        await self.audit.record(
            action="admin.department_updated",
            entity="department",
            entity_id=row.id,
            actor=actor,
            reason="configurazione",
        )
        await self.session.commit()
        return self._view(
            row, _DEPT_FIELDS
        )

    async def rooms(self, department_id: str | None) -> list[dict[str, Any]]:
        query = select(Room).order_by(Room.code)
        if department_id:
            query = query.where(Room.department_id == department_id)
        rows = (await self.session.scalars(query)).all()
        return [
            self._view(row, ("id", "department_id", "code", "name", "kind", "capacity", "active"))
            for row in rows
        ]

    async def create_room(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        department = await self.session.get(Department, str(data.get("department_id") or ""))
        if department is None:
            raise AppError(404, "admin.department_not_found")
        code = str(data.get("code") or "").strip().upper()
        name = str(data.get("name") or "").strip()
        if not code or not name:
            raise AppError(422, "admin.room_fields_required")
        exists = await self.session.scalar(
            select(Room).where(
                Room.department_id == department.id, Room.code == code
            )
        )
        if exists is not None:
            raise AppError(409, "admin.room_exists", {"code": code})
        row = Room(
            id=new_ulid(),
            department_id=department.id,
            code=code,
            name=name,
            kind=str(data.get("kind") or "DEGENZA").upper(),
            capacity=int(data.get("capacity") or 1),
            active=bool(data.get("active", True)),
        )
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="admin.room_created",
            entity="room",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return self._view(
            row, ("id", "department_id", "code", "name", "kind", "capacity", "active")
        )

    async def update_room(
        self, *, actor: Actor, room_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        row = await self.session.get(Room, room_id)
        if row is None:
            raise AppError(404, "admin.room_not_found")
        if data.get("name"):
            row.name = str(data["name"])
        if data.get("kind"):
            row.kind = str(data["kind"])
        if data.get("capacity") is not None:
            row.capacity = int(data["capacity"])
        if data.get("active") is not None:
            row.active = bool(data["active"])
        await self.session.flush()
        await self.audit.record(
            action="admin.room_updated",
            entity="room",
            entity_id=row.id,
            actor=actor,
            reason="configurazione",
        )
        await self.session.commit()
        return self._view(
            row, ("id", "department_id", "code", "name", "kind", "capacity", "active")
        )

    async def beds(self, room_id: str | None) -> list[dict[str, Any]]:
        query = select(Bed).order_by(Bed.code)
        if room_id:
            query = query.where(Bed.room_id == room_id)
        rows = (await self.session.scalars(query)).all()
        return [
            self._view(
                row,
                (
                    "id",
                    "room_id",
                    "code",
                    "status",
                    "isolation_capable",
                    "block_reason",
                    "blocked_at",
                ),
            )
            for row in rows
        ]

    async def create_bed(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        room = await self.session.get(Room, str(data.get("room_id") or ""))
        if room is None:
            raise AppError(404, "admin.room_not_found")
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "admin.bed_code_required")
        exists = await self.session.scalar(
            select(Bed).where(Bed.room_id == room.id, Bed.code == code)
        )
        if exists is not None:
            raise AppError(409, "admin.bed_exists", {"code": code})
        row = Bed(
            id=new_ulid(),
            room_id=room.id,
            code=code,
            status="FREE",
            isolation_capable=bool(data.get("isolation_capable", False)),
        )
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="admin.bed_created",
            entity="bed",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return self._view(
            row, ("id", "room_id", "code", "status", "isolation_capable", "block_reason")
        )

    async def update_bed(
        self, *, actor: Actor, bed_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        row = await self.session.get(Bed, bed_id)
        if row is None:
            raise AppError(404, "admin.bed_not_found")
        if data.get("status"):
            status = str(data["status"]).upper()
            if status not in ("FREE", "BLOCKED"):
                raise AppError(422, "admin.bed_status_invalid", {"status": status})
            if row.status == "OCCUPIED":
                raise AppError(409, "admin.bed_occupied")
            row.status = status
            if status == "BLOCKED":
                row.blocked_at = utcnow()
                row.blocked_by = actor.user_id
                row.block_reason = data.get("block_reason")
            else:
                row.blocked_at = None
                row.blocked_by = None
                row.block_reason = None
        if data.get("isolation_capable") is not None:
            row.isolation_capable = bool(data["isolation_capable"])
        await self.session.flush()
        await self.audit.record(
            action="admin.bed_updated",
            entity="bed",
            entity_id=row.id,
            actor=actor,
            reason=str(row.status),
        )
        await self.session.commit()
        return self._view(
            row, ("id", "room_id", "code", "status", "isolation_capable", "block_reason")
        )

    # -- parametri e organizzazione --------------------------------------
    async def parameters(self) -> list[dict[str, Any]]:
        org = await self._organization()
        rows = (
            await self.session.scalars(
                select(ConfigParameter)
                .where(ConfigParameter.organization_id == org.id)
                .order_by(ConfigParameter.key)
            )
        ).all()
        return [
            {
                "id": row.id,
                "key": row.key,
                "value": json.loads(row.value_json),
                "value_type": row.value_type,
                "description_key": row.description_key,
            }
            for row in rows
        ]

    async def set_parameter(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        org = await self._organization()
        key = str(data.get("key") or "").strip()
        if not key:
            raise AppError(422, "admin.parameter_key_required")
        row = await self.session.scalar(
            select(ConfigParameter).where(
                ConfigParameter.organization_id == org.id,
                ConfigParameter.key == key,
            )
        )
        value = data.get("value")
        if row is None:
            row = ConfigParameter(
                id=new_ulid(),
                organization_id=org.id,
                key=key,
                value_json=json.dumps(value, ensure_ascii=False),
                value_type=str(data.get("value_type") or "string"),
                description_key=data.get("description_key"),
            )
            self.session.add(row)
            action = "admin.parameter_created"
        else:
            row.value_json = json.dumps(value, ensure_ascii=False)
            if data.get("value_type"):
                row.value_type = str(data["value_type"])
            action = "admin.parameter_updated"
        await self.session.flush()
        await self.audit.record(
            action=action,
            entity="config_parameter",
            entity_id=row.id,
            actor=actor,
            reason=key,
        )
        await self.session.commit()
        return {
            "id": row.id,
            "key": row.key,
            "value": json.loads(row.value_json),
            "value_type": row.value_type,
            "description_key": row.description_key,
        }

    async def organization(self) -> dict[str, Any]:
        org = await self._organization()
        return self._view(
            org,
            (
                "id",
                "name",
                "legal_name",
                "tax_code",
                "address",
                "phone",
                "logo_path",
                "timezone",
                "default_locale",
            ),
        )

    async def update_organization(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        org = await self._organization()
        for field in (
            "name",
            "legal_name",
            "tax_code",
            "address",
            "phone",
            "logo_path",
            "timezone",
            "default_locale",
        ):
            if data.get(field) is not None:
                setattr(org, field, data[field])
        await self.session.flush()
        await self.audit.record(
            action="admin.organization_updated",
            entity="organization",
            entity_id=org.id,
            actor=actor,
            reason="dati struttura",
        )
        await self.session.commit()
        return await self.organization()

    # -- tipi di dimissione e codici -------------------------------------
    async def discharge_types(self) -> list[dict[str, Any]]:
        rows = (
            await self.session.scalars(
                select(DischargeType).order_by(DischargeType.code)
            )
        ).all()
        return [
            self._view(row, ("id", "code", "name_key", "outcome", "sdo_code", "active"))
            for row in rows
        ]

    async def create_discharge_type(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        code = str(data.get("code") or "").strip().upper()
        if not code:
            raise AppError(422, "admin.discharge_type_code_required")
        if await self.session.scalar(
            select(DischargeType).where(DischargeType.code == code)
        ):
            raise AppError(409, "admin.discharge_type_exists", {"code": code})
        outcome = str(data.get("outcome") or "ORDINARY").upper()
        if outcome not in enums.DISCHARGE_OUTCOMES:
            raise AppError(422, "admin.discharge_outcome_invalid", {"outcome": outcome})
        row = DischargeType(
            id=new_ulid(),
            code=code,
            name_key=str(data.get("name_key") or f"discharge.{code.lower()}"),
            outcome=outcome,
            sdo_code=data.get("sdo_code"),
            active=bool(data.get("active", True)),
        )
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="admin.discharge_type_created",
            entity="discharge_type",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return self._view(
            row, ("id", "code", "name_key", "outcome", "sdo_code", "active")
        )

    async def update_discharge_type(
        self, *, actor: Actor, type_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        row = await self.session.get(DischargeType, type_id)
        if row is None:
            raise AppError(404, "admin.discharge_type_not_found")
        if data.get("name_key"):
            row.name_key = str(data["name_key"])
        if data.get("outcome"):
            outcome = str(data["outcome"]).upper()
            if outcome not in enums.DISCHARGE_OUTCOMES:
                raise AppError(422, "admin.discharge_outcome_invalid", {"outcome": outcome})
            row.outcome = outcome
        if data.get("sdo_code"):
            row.sdo_code = str(data["sdo_code"])
        if data.get("active") is not None:
            row.active = bool(data["active"])
        await self.session.flush()
        await self.audit.record(
            action="admin.discharge_type_updated",
            entity="discharge_type",
            entity_id=row.id,
            actor=actor,
            reason="configurazione",
        )
        await self.session.commit()
        return self._view(
            row, ("id", "code", "name_key", "outcome", "sdo_code", "active")
        )

    async def search_codes(self, *, q: str, limit: int) -> list[dict[str, Any]]:
        cleaned = q.strip()
        if len(cleaned) < 2:
            raise AppError(422, "admin.code_query_too_short")
        rows = (
            await self.session.execute(
                select(
                    Diagnosis.coding_system,
                    Diagnosis.code,
                    func.count(Diagnosis.id).label("uses"),
                )
                .where(Diagnosis.code.ilike(f"%{cleaned}%"))
                .group_by(Diagnosis.coding_system, Diagnosis.code)
                .order_by(func.count(Diagnosis.id).desc())
                .limit(limit)
            )
        ).mappings().all()
        return [dict(row) for row in rows]

    # -- ruoli ------------------------------------------------------------
    async def roles(self) -> list[dict[str, Any]]:
        rows = (await self.session.scalars(select(Role).order_by(Role.code))).all()
        return [
            {
                "id": row.id,
                "code": row.code,
                "name_key": row.name_key,
                "description_key": row.description_key,
                "is_system": row.is_system,
                "permissions": sorted(perm.code for perm in row.permissions),
            }
            for row in rows
        ]

    async def create_role(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        code = str(data.get("code") or "").strip()
        if len(code) < 2:
            raise AppError(422, "admin.role_code_required")
        if await self.session.scalar(select(Role).where(Role.code == code)):
            raise AppError(409, "admin.role_exists", {"code": code})
        row = Role(
            id=new_ulid(),
            code=code,
            name_key=str(data.get("name_key") or f"role.{code}"),
            description_key=data.get("description_key"),
            is_system=False,
        )
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            action="admin.role_created",
            entity="role",
            entity_id=row.id,
            actor=actor,
            reason=code,
        )
        await self.session.commit()
        return {
            "id": row.id,
            "code": row.code,
            "name_key": row.name_key,
            "description_key": row.description_key,
            "is_system": row.is_system,
            "permissions": [],
        }

    async def update_role(
        self, *, actor: Actor, role_id: str, data: Mapping[str, Any]
    ) -> dict[str, Any]:
        row = await self.session.get(Role, role_id)
        if row is None:
            raise AppError(404, "admin.role_not_found")
        if data.get("name_key"):
            row.name_key = str(data["name_key"])
        if data.get("description_key") is not None:
            row.description_key = str(data["description_key"])
        await self.session.flush()
        await self.audit.record(
            action="admin.role_updated",
            entity="role",
            entity_id=row.id,
            actor=actor,
            reason=row.code,
        )
        await self.session.commit()
        return next(role for role in await self.roles() if role["id"] == row.id)

    async def set_role_permissions(
        self, *, actor: Actor, role_id: str, codes: list[str]
    ) -> dict[str, Any]:
        row = await self.session.get(Role, role_id)
        if row is None:
            raise AppError(404, "admin.role_not_found")
        unique = sorted({code for code in codes if code.strip()})
        permissions = (
            await self.session.scalars(
                select(Permission).where(Permission.code.in_(unique))
            )
        ).all()
        found = {permission.code for permission in permissions}
        missing = [code for code in unique if code not in found]
        if missing:
            raise AppError(422, "admin.permissions_unknown", {"missing": missing})
        row.permissions = list(permissions)
        await self.session.flush()
        await self.audit.record(
            action="admin.role_permissions_updated",
            entity="role",
            entity_id=row.id,
            actor=actor,
            reason=f"permessi={len(unique)}",
        )
        await self.session.commit()
        return next(role for role in await self.roles() if role["id"] == row.id)

    # -- backup e sistema -------------------------------------------------
    def _backup_dir(self) -> Path:
        path = Path(self.settings.artifact_dir) / "backups"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _database_path(self) -> Path:
        url = self.settings.database_url
        if "///" not in url:
            raise AppError(422, "admin.backup_only_sqlite")
        return Path(url.split("///", 1)[1])

    async def create_backup(self, *, actor: Actor) -> dict[str, Any]:
        db_path = self._database_path()
        if not db_path.exists():
            raise AppError(404, "admin.database_file_not_found")
        raw = db_path.read_bytes()
        backup_id = new_ulid()
        token = get_encryptor().encrypt(
            base64.b64encode(raw).decode("ascii"), aad=f"backup:{backup_id}"
        )
        payload = {
            "id": backup_id,
            "created_at": utcnow().isoformat(),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "size": len(raw),
            "payload": token,
        }
        target = self._backup_dir() / f"{backup_id}.ocbackup"
        target.write_text(json.dumps(payload), encoding="utf-8")
        await self.audit.record(
            action="admin.backup_created",
            entity="backup",
            entity_id=backup_id,
            actor=actor,
            reason=f"size={len(raw)}",
        )
        await self.session.commit()
        return self._backup_view(payload)

    def _backup_view(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "id": payload["id"],
            "created_at": payload["created_at"],
            "sha256": payload["sha256"],
            "size": payload["size"],
        }

    async def backups(self) -> list[dict[str, Any]]:
        rows = []
        for path in sorted(self._backup_dir().glob("*.ocbackup")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            rows.append(self._backup_view(payload))
        return sorted(rows, key=lambda row: row["created_at"], reverse=True)

    async def system_info(self) -> dict[str, Any]:
        has_migrations = await self.session.scalar(
            text(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table' AND name = 'alembic_version'"
            )
        )
        version = (
            await self.session.scalar(text("SELECT version_num FROM alembic_version"))
            if has_migrations
            else None
        )
        db_path = self._database_path()
        backups = await self.backups()
        usage = shutil.disk_usage(db_path.parent if db_path.parent.exists() else Path("."))
        return {
            "version": __version__,
            "migration": version,
            "python": platform.python_version(),
            "database_size": db_path.stat().st_size if db_path.exists() else 0,
            "disk_free": usage.free,
            "backups": len(backups),
            "last_backup_at": backups[0]["created_at"] if backups else None,
            "server_time": datetime.now().astimezone().isoformat(),
        }


__all__ = ["AdminConfigService"]
