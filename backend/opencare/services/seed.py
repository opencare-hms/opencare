# SPDX-License-Identifier: AGPL-3.0-or-later
"""Seed idempotente dei dati di base (Fase 1)."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.ids import new_ulid
from opencare.core.security import (
    check_password_policy,
    generate_password,
    hash_password,
    is_valid_username,
    normalize_username,
)
from opencare.db.models import (
    Bed,
    Department,
    DischargeType,
    DocumentTemplate,
    DocumentTemplateVersion,
    FastTrack,
    HealthcareProcedure,
    Organization,
    Permission,
    RadiologyExam,
    ReportTemplate,
    Role,
    Room,
    TriageCode,
    TriageRule,
    User,
)
from opencare.domain.rbac import (
    PERMISSION_CODES,
    ROLE_DEFINITIONS,
    permission_description_key,
    permission_module,
)
from opencare.repositories.users import RoleRepository, UserRepository

# Struttura di setup: ospita l'amministratore predefinito e crea le altre.
SETUP_STRUCTURE_CODE = "SETUP01"
SETUP_STRUCTURE_NAME = "Admin Setup"

DEPARTMENTS: tuple[tuple[str, str, str, bool, int], ...] = (
    ("PS", "Pronto Soccorso", "ER", True, 0),
    ("MED", "Medicina Interna", "WARD", False, 40),
    ("CHIR", "Chirurgia Generale", "WARD", False, 32),
    ("ORT", "Ortopedia", "WARD", False, 24),
    ("CARD", "Cardiologia", "WARD", False, 20),
    ("PED", "Pediatria", "WARD", False, 18),
    ("OST", "Ostetricia e Ginecologia", "WARD", False, 24),
    ("TIN", "Terapia Intensiva", "ICU", False, 8),
    ("RAD", "Radiologia", "DIAGNOSTIC", False, 0),
)


@dataclass
class SeedResult:
    organization: Organization
    departments: list[Department]
    permissions_created: int
    roles_created: int
    admin: User
    admin_password: str | None


async def seed_core(
    session: AsyncSession,
    settings: Settings,
    *,
    admin_username: str = "admin",
    admin_password: str | None = None,
    admin_full_name: str = "Amministratore OpenCare",
    admin_professional_role: str = "AMMINISTRATIVO",
) -> SeedResult:
    organization = await session.scalar(
        select(Organization).where(Organization.code == SETUP_STRUCTURE_CODE)
    )
    if organization is None:
        organization = Organization(
            id=new_ulid(),
            code=SETUP_STRUCTURE_CODE,
            name=SETUP_STRUCTURE_NAME,
            legal_name=settings.organization_legal_name,
            timezone=settings.timezone,
            default_locale=settings.default_locale,
        )
        session.add(organization)
        await session.flush()

    departments = await _seed_departments(session, organization)
    await _seed_rooms_and_beds(session, departments)
    await _seed_discharge_types(session)
    await _seed_triage_catalog(session, departments)
    await _seed_radiology_exams(session)
    await _seed_healthcare_procedures(session)
    await _seed_report_templates(session)
    permissions_created = await _seed_permissions(session)
    roles_created = await _seed_roles(session)

    username = normalize_username(admin_username)
    if not is_valid_username(username):
        raise AppError(422, "admin.username_invalid", {"username": admin_username})

    users = UserRepository(session)
    roles_repo = RoleRepository(session)
    admin_role = await roles_repo.get_by_code("admin")
    if admin_role is None:
        raise AppError(500, "admin.role_missing", {"role": "admin"})

    generated_password: str | None = None
    admin = await users.get_by_username(organization.id, username)
    if admin is None:
        if admin_password is None:
            while True:
                generated_password = generate_password()
                if (
                    check_password_policy(
                        generated_password,
                        username=username,
                        min_length=settings.password_min_length,
                    )
                    is None
                ):
                    break
        else:
            generated_password = admin_password
            problem = check_password_policy(
                generated_password,
                username=username,
                min_length=settings.password_min_length,
            )
            if problem:
                raise AppError(422, problem, {"min_length": settings.password_min_length})

        admin = User(
            organization_id=organization.id,
            username=username,
            full_name=admin_full_name,
            password_hash=hash_password(generated_password),
            professional_role=admin_professional_role,
            active=True,
            must_change_password=True,
        )
        admin.roles = [admin_role]
        session.add(admin)
        await session.flush()
    else:
        # Non si toccano password o stato: solo il ruolo amministratore.
        if admin_role not in admin.roles:
            admin.roles.append(admin_role)
            await session.flush()
        generated_password = None

    await _seed_document_templates(session, admin)
    await session.commit()
    return SeedResult(
        organization=organization,
        departments=departments,
        permissions_created=permissions_created,
        roles_created=roles_created,
        admin=admin,
        admin_password=generated_password,
    )


async def _seed_document_templates(session: AsyncSession, admin: User) -> None:
    """Modelli di documento di base con prima versione pubblicata."""
    from opencare.services.documents import DEMO_DOCUMENT_TEMPLATES

    existing = {
        template.code: template
        for template in (await session.scalars(select(DocumentTemplate))).all()
    }
    for item in DEMO_DOCUMENT_TEMPLATES:
        template = existing.get(item["code"])
        if template is None:
            template = DocumentTemplate(
                id=new_ulid(),
                code=item["code"],
                name_key=item["name_key"],
                category=item["category"],
                language=item["language"],
                active=True,
            )
            session.add(template)
            await session.flush()
        template.name_key = item["name_key"]
        template.category = item["category"]
        template.language = item["language"]
        template.active = True
        if template.current_version_id:
            continue
        version = DocumentTemplateVersion(
            id=new_ulid(),
            template_id=template.id,
            version_no=1,
            body_jinja=item["body"],
            variables_schema_json=json.dumps(
                {"variables": item["variables"]}, ensure_ascii=False, sort_keys=True
            ),
            published=True,
            created_by=admin.id,
        )
        session.add(version)
        await session.flush()
        template.current_version_id = version.id
    await session.flush()


async def _seed_radiology_exams(session: AsyncSession) -> None:
    """Nomenclatore di radiologia: voci comuni, idempotenti per codice."""
    rm_prep = "Rimuovere oggetti metallici; questionario di sicurezza RM."
    catalog: tuple[tuple[str, str, str, str, bool, int, str | None], ...] = (
        ("RX-TORACE", "RX torace", "RX", "Torace", False, 10, None),
        ("RX-TORACE-2P", "RX torace 2 proiezioni", "RX", "Torace", False, 15, None),
        ("RX-ADDOME", "RX addome diretto", "RX", "Addome", False, 15, None),
        ("RX-OSSA", "RX segmento osseo", "RX", "Scheletro", False, 15, None),
        ("RX-COLONNA-LS", "RX colonna lombosacrale", "RX", "Rachide", False, 15, None),
        ("TC-ENCEFALO", "TC encefalo", "CT", "Encefalo", False, 20, None),
        ("TC-TORACE-HRCT", "TC torace alta risoluzione", "CT", "Torace", False, 25, None),
        (
            "TC-ADDOME-CONTR",
            "TC addome con contrasto",
            "CT",
            "Addome",
            True,
            30,
            "Digiuno da 6 ore; creatinina recente; verificare allergia al mezzo di contrasto.",
        ),
        ("TC-COLONNA", "TC colonna", "CT", "Rachide", False, 25, None),
        ("RM-ENCEFALO", "RM encefalo", "MR", "Encefalo", False, 40, rm_prep),
        ("RM-RACHIDE-LS", "RM rachide lombosacrale", "MR", "Rachide", False, 40, rm_prep),
        ("RM-SPALLA", "RM spalla", "MR", "Spalla", False, 35, rm_prep),
        ("US-ADDOME", "Ecografia addome completo", "US", "Addome", False, 20, "Digiuno da 6 ore."),
        ("US-TIROIDE", "Ecografia tiroidea", "US", "Collo", False, 15, None),
        (
            "US-VENE-ARTI",
            "Eco-Doppler venoso arti inferiori",
            "US",
            "Arti inferiori",
            False,
            25,
            None,
        ),
        (
            "MAMMO-BIL",
            "Mammografia bilaterale",
            "MAMMO",
            "Mammella",
            False,
            20,
            "Non applicare deodoranti il giorno dell'esame.",
        ),
    )
    existing = {
        exam.code for exam in (await session.scalars(select(RadiologyExam))).all()
    }
    for code, name, modality, body_part, contrast, duration, preparation in catalog:
        if code in existing:
            continue
        session.add(
            RadiologyExam(
                id=new_ulid(),
                code=code,
                name=name,
                modality=modality,
                body_part=body_part,
                contrast_required=contrast,
                duration_minutes=duration,
                preparation_enc=preparation,
                active=True,
            )
        )
    await session.flush()


async def _seed_healthcare_procedures(session: AsyncSession) -> None:
    """Nomenclatore delle prestazioni: oltre 1000 voci, idempotente per codice."""
    from opencare.services.procedure_catalog import PROCEDURE_CATALOG

    existing = {
        code
        for code in (await session.scalars(select(HealthcareProcedure.code))).all()
    }
    for code, name, category, tariff in PROCEDURE_CATALOG:
        if code in existing:
            continue
        session.add(
            HealthcareProcedure(
                code=code,
                name=name,
                category=category,
                tariff=tariff,
                active=True,
            )
        )
    await session.flush()


async def _seed_report_templates(session: AsyncSession) -> None:
    """Modelli di referto di base, idempotenti per codice."""
    from opencare.services.reports import DEMO_TEMPLATES

    existing = {
        template.code: template
        for template in (await session.scalars(select(ReportTemplate))).all()
    }
    for code, name_key, specialty, kind, variables in DEMO_TEMPLATES:
        schema = json.dumps({"variables": variables}, ensure_ascii=False, sort_keys=True)
        template = existing.get(code)
        if template is None:
            session.add(
                ReportTemplate(
                    id=new_ulid(),
                    code=code,
                    name_key=name_key,
                    specialty=specialty,
                    kind=kind,
                    schema_json=schema,
                    active=True,
                )
            )
            continue
        template.name_key = name_key
        template.specialty = specialty
        template.kind = kind
        template.schema_json = schema
        template.active = True
    await session.flush()


async def _seed_departments(
    session: AsyncSession, organization: Organization
) -> list[Department]:
    existing = {
        department.code: department
        for department in (
            await session.scalars(
                select(Department).where(Department.organization_id == organization.id)
            )
        ).all()
    }
    result: list[Department] = []
    for code, name, kind, is_er, beds in DEPARTMENTS:
        department = existing.get(code)
        if department is None:
            department = Department(
                id=new_ulid(),
                organization_id=organization.id,
                code=code,
                name=name,
                kind=kind,
                is_er=is_er,
                beds_count=beds,
                active=True,
            )
            session.add(department)
        result.append(department)
    await session.flush()
    return result


async def _seed_rooms_and_beds(
    session: AsyncSession, departments: list[Department]
) -> None:
    """Stanze e letti dimostrativi: utili alla mappa letti, non clinici."""
    existing_rooms = {
        (room.department_id, room.code): room
        for room in (await session.scalars(select(Room))).all()
    }
    existing_beds = {
        (bed.room_id, bed.code): bed for bed in (await session.scalars(select(Bed))).all()
    }
    for department in departments:
        if department.code == "PS":
            layout = [
                ("OBI", "Osservazione breve", "OBI", 2),
                ("PS-01", "Sala visita 1", "BOX", 1),
                ("PS-02", "Sala visita 2", "BOX", 1),
                ("PS-03", "Sala visita 3", "BOX", 1),
                ("PS-ISO", "Sala isolamento", "ISOLATION", 1),
            ]
        elif department.code == "RAD":
            layout = [
                ("RX-1", "Sala RX 1", "IMAGING", 1),
                ("RX-2", "Sala RX 2", "IMAGING", 1),
                ("TC-1", "Sala TC", "IMAGING", 1),
                ("RM-1", "Sala RM", "IMAGING", 1),
                ("ECO-1", "Sala ecografia", "IMAGING", 1),
                ("MAMMO-1", "Sala mammografia", "IMAGING", 1),
            ]
        elif department.beds_count:
            rooms = max(1, department.beds_count // 2)
            layout = [
                (f"{department.code}-{index:02d}", f"Camera {index}", "WARD", 2)
                for index in range(1, rooms + 1)
            ]
        else:
            continue
        for _order, (code, name, kind, capacity) in enumerate(layout, start=1):
            room = existing_rooms.get((department.id, code))
            if room is None:
                room = Room(
                    department_id=department.id,
                    code=code,
                    name=name,
                    kind=kind,
                    capacity=capacity,
                    active=True,
                )
                session.add(room)
                await session.flush()
                existing_rooms[(department.id, code)] = room
            if kind == "IMAGING":
                # Le sale di diagnostica non hanno letti.
                continue
            for letter in "ABCDEFGH"[:capacity]:
                if (room.id, letter) in existing_beds:
                    continue
                bed = Bed(
                    room_id=room.id,
                    code=letter,
                    status="FREE",
                    isolation_capable=kind in ("OBI", "ISOLATION"),
                )
                session.add(bed)
                existing_beds[(room.id, letter)] = bed
    await session.flush()


async def _seed_discharge_types(session: AsyncSession) -> None:
    catalog = (
        ("HOME", "adt.discharge_type.home", "HOME", "1"),
        ("TRANSFER", "adt.discharge_type.transfer", "TRANSFER", "2"),
        ("VOLUNTARY", "adt.discharge_type.voluntary", "VOLUNTARY", "3"),
        ("DECEASED", "adt.discharge_type.deceased", "DECEASED", "4"),
        ("AGAINST_ADVICE", "adt.discharge_type.against_advice", "AGAINST_ADVICE", "5"),
    )
    existing = {
        row.code: row for row in (await session.scalars(select(DischargeType))).all()
    }
    for code, name_key, outcome, sdo_code in catalog:
        if code in existing:
            continue
        session.add(
            DischargeType(
                code=code,
                name_key=name_key,
                outcome=outcome,
                sdo_code=sdo_code,
                active=True,
            )
        )
    await session.flush()


async def _seed_triage_catalog(
    session: AsyncSession, departments: list[Department]
) -> None:
    """Codici colore, regole di suggerimento e percorsi rapidi (Fase 4)."""
    codes = (
        ("RED", "er.triage_code.red", "#D32F2F", "stop", 0, 5, 1),
        ("ORANGE", "er.triage_code.orange", "#F57C00", "up", 15, 15, 2),
        ("BLUE", "er.triage_code.blue", "#1976D2", "square", 60, 30, 3),
        ("GREEN", "er.triage_code.green", "#388E3C", "circle", 120, 60, 4),
        ("WHITE", "er.triage_code.white", "#9E9E9E", "ring", 240, 120, 5),
    )
    existing_codes = {
        row.code for row in (await session.scalars(select(TriageCode))).all()
    }
    for code, label_key, color, icon, target, reassess, priority in codes:
        if code in existing_codes:
            continue
        session.add(
            TriageCode(
                code=code,
                label_key=label_key,
                color_hex=color,
                icon=icon,
                target_minutes=target,
                reassessment_minutes=reassess,
                priority=priority,
                active=True,
            )
        )

    rules = (
        (
            "news2_critico",
            1,
            "RED",
            50,
            "er.triage_rule.news2_critico",
            [{"field": "news2", "op": "gte", "value": 7}],
        ),
        (
            "trauma_maggiore",
            2,
            "RED",
            40,
            "er.triage_rule.trauma_maggiore",
            [{"field": "trauma", "op": "eq", "value": True}],
        ),
        (
            "ipoossia",
            3,
            "ORANGE",
            30,
            "er.triage_rule.ipoossia",
            [{"field": "spo2", "op": "lt", "value": 90}],
        ),
        (
            "ipotensione",
            4,
            "ORANGE",
            30,
            "er.triage_rule.ipotensione",
            [{"field": "systolic_bp", "op": "lt", "value": 90}],
        ),
        (
            "dolore_severo",
            5,
            "ORANGE",
            20,
            "er.triage_rule.dolore_severo",
            [{"field": "pain_nrs", "op": "gte", "value": 8}],
        ),
        (
            "coscienza_ridotta",
            6,
            "ORANGE",
            20,
            "er.triage_rule.coscienza_ridotta",
            [{"field": "gcs_total", "op": "lte", "value": 13}],
        ),
    )
    existing_rules = {
        row.name for row in (await session.scalars(select(TriageRule))).all()
    }
    for name, priority, output, score, explanation, conditions in rules:
        if name in existing_rules:
            continue
        session.add(
            TriageRule(
                name=name,
                priority=priority,
                output_code=output,
                score=score,
                explanation_key=explanation,
                conditions_json=json.dumps(conditions, sort_keys=True),
                active=True,
            )
        )

    ps = next((item for item in departments if item.is_er), None)
    existing_tracks = {
        row.code for row in (await session.scalars(select(FastTrack))).all()
    }
    for code, name, target in (
        ("OCULISTICA", "Percorso oculistica", 45),
        ("ORTOPEDIA", "Percorso ortopedia minore", 60),
    ):
        if code in existing_tracks:
            continue
        session.add(
            FastTrack(
                code=code,
                name=name,
                department_id=ps.id if ps else None,
                target_minutes=target,
                active=True,
            )
        )
    await session.flush()


async def _seed_permissions(session: AsyncSession) -> int:
    existing = {
        permission.code: permission
        for permission in (await session.scalars(select(Permission))).all()
    }
    created = 0
    for code in PERMISSION_CODES:
        if code in existing:
            existing[code].module = permission_module(code)
            existing[code].description_key = permission_description_key(code)
            continue
        session.add(
            Permission(
                id=new_ulid(),
                code=code,
                description_key=permission_description_key(code),
                module=permission_module(code),
            )
        )
        created += 1
    await session.flush()
    return created


async def _seed_roles(session: AsyncSession) -> int:
    permissions = {
        permission.code: permission
        for permission in (await session.scalars(select(Permission))).all()
    }
    existing = {role.code: role for role in (await session.scalars(select(Role))).all()}
    created = 0
    for definition in ROLE_DEFINITIONS:
        role = existing.get(definition.code)
        if role is None:
            role = Role(
                id=new_ulid(),
                code=definition.code,
                name_key=definition.name_key,
                description_key=definition.description_key,
                is_system=True,
            )
            session.add(role)
            created += 1
        role.name_key = definition.name_key
        role.description_key = definition.description_key
        role.is_system = True
        role.permissions = [permissions[code] for code in definition.permissions]
    await session.flush()
    return created
