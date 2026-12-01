# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalogo dei permessi e ruoli di sistema.

I codici provengono da ``docs/04-api.md`` (colonna "Permesso"): sono il
contratto tra API e RBAC. Ogni ruolo è un insieme di permessi; i ruoli di
sistema non sono modificabili nei permessi base ma possono essere clonati.
Le fasi successive aggiungono codici al catalogo e il seed è rieseguibile.
"""

from __future__ import annotations

from dataclasses import dataclass

# Codici nell'ordine alfabetico, estratti dal contratto API.
PERMISSION_CODES: tuple[str, ...] = (
    "admin.audit.read",
    "admin.backup",
    "admin.config.read",
    "admin.config.write",
    "admin.roles.read",
    "admin.roles.write",
    "admin.security.btg.read",
    "admin.structures.write",
    "admin.system.read",
    "admin.templates.read",
    "admin.templates.write",
    "admin.users.read",
    "admin.users.write",
    "adt.admission.create",
    "adt.admission.discharge",
    "adt.bed.manage",
    "adt.clinical.record",
    "adt.nursing.record",
    "adt.read",
    "adt.transfer",
    "archive.create",
    "archive.read",
    "billing.cash",
    "billing.exemption.manage",
    "billing.invoice",
    "billing.manage",
    "billing.read",
    "compliance.manage",
    "compliance.read",
    "document.cancel",
    "document.create",
    "document.edit",
    "document.issue",
    "document.read",
    "document.sign",
    "er.access.assign",
    "er.access.close",
    "er.access.create",
    "er.access.read",
    "er.access.update",
    "er.clinical.record",
    "er.register.read",
    "er.state.rectify",
    "er.stats.read",
    "er.triage.create",
    "fhir.read",
    "flow.build",
    "flow.read",
    "flow.validate",
    "gdpr.erase",
    "imaging.create",
    "imaging.read",
    "lab.catalog.manage",
    "lab.read",
    "lab.request.create",
    "lab.result.enter",
    "lab.result.validate",
    "lab.work",
    "maternal.delivery",
    "maternal.manage",
    "maternal.read",
    "notification.create",
    "notification.read",
    "opd.book",
    "opd.checkin",
    "opd.prescribe",
    "opd.read",
    "opd.schedule",
    "opd.visit.create",
    "patient.alert.manage",
    "patient.consent.manage",
    "patient.create",
    "patient.create_provisional",
    "patient.identity.confirm",
    "patient.merge.execute",
    "patient.merge.read",
    "patient.read",
    "patient.status.override",
    "patient.update",
    "pharmacy.catalog.manage",
    "pharmacy.kit.check",
    "pharmacy.read",
    "pharmacy.stock.manage",
    "protocol.read",
    "radiology.catalog.manage",
    "radiology.read",
    "radiology.report",
    "radiology.request",
    "radiology.work",
    "report.create",
    "report.deliver",
    "report.read",
    "report.version.cancel",
    "report.version.edit",
    "report.version.rectify",
    "report.version.review",
    "report.version.sign",
    "report.version.submit",
    "report.version.validate",
    "retention.execute",
    "security.btg.request",
    "stats.read",
    "vaccination.manage",
    "vaccination.read",
)

PERMISSION_SET = frozenset(PERMISSION_CODES)


@dataclass(frozen=True)
class RoleDefinition:
    code: str
    name_key: str
    description_key: str
    permissions: tuple[str, ...]


def _role(
    code: str, permissions: tuple[str, ...], description: str | None = None
) -> RoleDefinition:
    return RoleDefinition(
        code=code,
        name_key=f"roles.{code}.name",
        description_key=f"roles.{code}.description",
        permissions=permissions,
    )


_MEDICAL_DIRECTOR = (
    "admin.audit.read",
    "admin.config.read",
    "admin.security.btg.read",
    "admin.system.read",
    "er.state.rectify",
    "adt.admission.create",
    "adt.admission.discharge",
    "adt.bed.manage",
    "adt.clinical.record",
    "adt.read",
    "adt.transfer",
    "archive.read",
    "billing.read",
    "compliance.manage",
    "compliance.read",
    "document.create",
    "document.issue",
    "document.read",
    "document.sign",
    "er.access.read",
    "er.register.read",
    "er.stats.read",
    "gdpr.erase",
    "imaging.read",
    "lab.read",
    "maternal.read",
    "opd.read",
    "patient.alert.manage",
    "patient.consent.manage",
    "patient.merge.read",
    "patient.read",
    "patient.update",
    "pharmacy.read",
    "protocol.read",
    "report.create",
    "report.read",
    "report.version.review",
    "report.version.sign",
    "report.version.validate",
    "radiology.read",
    "security.btg.request",
    "stats.read",
    "vaccination.read",
)

_ER_DOCTOR = (
    "adt.clinical.record",
    "adt.read",
    "document.create",
    "document.read",
    "document.sign",
    "er.access.assign",
    "er.access.close",
    "er.access.create",
    "er.access.read",
    "er.access.update",
    "er.clinical.record",
    "er.register.read",
    "er.stats.read",
    "er.triage.create",
    "imaging.create",
    "imaging.read",
    "lab.read",
    "lab.request.create",
    "notification.create",
    "opd.prescribe",
    "patient.create",
    "patient.read",
    "patient.update",
    "radiology.read",
    "radiology.request",
    "report.create",
    "report.read",
    "report.version.edit",
    "report.version.sign",
    "report.version.submit",
    "security.btg.request",
    "stats.read",
)

_ER_TRIAGE_NURSE = (
    "adt.read",
    "document.read",
    "er.access.create",
    "er.access.read",
    "er.clinical.record",
    "er.triage.create",
    "lab.read",
    "lab.request.create",
    "notification.create",
    "patient.create_provisional",
    "patient.read",
    "radiology.read",
    "radiology.request",
    "security.btg.request",
)

_WARD_DOCTOR = (
    "adt.admission.create",
    "adt.admission.discharge",
    "adt.clinical.record",
    "adt.read",
    "adt.transfer",
    "document.create",
    "radiology.read",
    "radiology.request",
    "document.read",
    "document.sign",
    "er.access.read",
    "imaging.create",
    "imaging.read",
    "lab.read",
    "lab.request.create",
    "notification.create",
    "opd.prescribe",
    "patient.read",
    "patient.update",
    "report.create",
    "report.read",
    "report.version.edit",
    "report.version.sign",
    "report.version.submit",
    "security.btg.request",
    "stats.read",
)

_WARD_NURSE = (
    "adt.bed.manage",
    "adt.clinical.record",
    "adt.nursing.record",
    "adt.read",
    "adt.transfer",
    "document.read",
    "er.access.read",
    "lab.request.create",
    "notification.create",
    "patient.read",
    "radiology.read",
    "security.btg.request",
)

_OUTPATIENT_DOCTOR = (
    "document.create",
    "document.issue",
    "document.read",
    "imaging.create",
    "imaging.read",
    "lab.read",
    "lab.request.create",
    "opd.book",
    "opd.checkin",
    "opd.prescribe",
    "opd.read",
    "opd.schedule",
    "opd.visit.create",
    "patient.create",
    "radiology.read",
    "radiology.request",
    "patient.read",
    "patient.update",
    "report.create",
    "report.read",
    "report.version.edit",
    "report.version.sign",
    "report.version.submit",
    "security.btg.request",
    "stats.read",
)

_LAB_TECHNICIAN = (
    "document.read",
    "imaging.create",
    "imaging.read",
    "lab.catalog.manage",
    "lab.read",
    "lab.request.create",
    "lab.result.enter",
    "lab.result.validate",
    "lab.work",
    "patient.read",
    "radiology.read",
    "radiology.work",
    "report.read",
    "security.btg.request",
)

_PHARMACIST = (
    "document.read",
    "patient.read",
    "pharmacy.catalog.manage",
    "pharmacy.kit.check",
    "pharmacy.read",
    "pharmacy.stock.manage",
    "security.btg.request",
)

_ADMIN_STAFF = (
    "adt.admission.create",
    "adt.read",
    "archive.create",
    "archive.read",
    "billing.exemption.manage",
    "billing.read",
    "document.create",
    "document.issue",
    "document.read",
    "flow.build",
    "flow.read",
    "flow.validate",
    "notification.create",
    "opd.book",
    "opd.checkin",
    "opd.schedule",
    "patient.alert.manage",
    "patient.consent.manage",
    "patient.create",
    "patient.create_provisional",
    "patient.identity.confirm",
    "patient.merge.execute",
    "patient.merge.read",
    "patient.read",
    "patient.update",
    "protocol.read",
    "security.btg.request",
    "stats.read",
)

_CASHIER = (
    "billing.cash",
    "billing.exemption.manage",
    "billing.invoice",
    "billing.manage",
    "billing.read",
    "document.read",
    "flow.read",
    "patient.read",
    "security.btg.request",
    "stats.read",
)

_MIDWIFE = (
    "adt.admission.create",
    "adt.read",
    "document.create",
    "document.read",
    "maternal.delivery",
    "maternal.manage",
    "maternal.read",
    "opd.read",
    "patient.create",
    "patient.read",
    "patient.update",
    "report.create",
    "report.read",
    "report.version.edit",
    "report.version.sign",
    "security.btg.request",
    "vaccination.read",
)

_READONLY_AUDITOR = (
    "admin.audit.read",
    "admin.config.read",
    "admin.roles.read",
    "admin.security.btg.read",
    "admin.system.read",
)

# I ruoli di sistema. ``admin`` riceve l'intero catalogo al momento del seed.
_RADIOLOGIST = (
    "adt.read",
    "document.read",
    "er.access.read",
    "notification.create",
    "patient.read",
    "radiology.catalog.manage",
    "radiology.read",
    "radiology.report",
    "report.read",
    "security.btg.request",
    "stats.read",
)


ROLE_DEFINITIONS: tuple[RoleDefinition, ...] = (
    _role("admin", PERMISSION_CODES),
    _role("medical_director", _MEDICAL_DIRECTOR),
    _role("er_doctor", _ER_DOCTOR),
    _role("er_triage_nurse", _ER_TRIAGE_NURSE),
    _role("ward_doctor", _WARD_DOCTOR),
    _role("ward_nurse", _WARD_NURSE),
    _role("outpatient_doctor", _OUTPATIENT_DOCTOR),
    _role("lab_technician", _LAB_TECHNICIAN),
    _role("radiologist", _RADIOLOGIST),
    _role("pharmacist", _PHARMACIST),
    _role("admin_staff", _ADMIN_STAFF),
    _role("cashier", _CASHIER),
    _role("midwife", _MIDWIFE),
    _role("readonly_auditor", _READONLY_AUDITOR),
)

ROLE_CODES: tuple[str, ...] = tuple(role.code for role in ROLE_DEFINITIONS)


def permission_module(code: str) -> str:
    return code.split(".", 1)[0]


def permission_description_key(code: str) -> str:
    return f"permissions.{code}"


def role_definition(code: str) -> RoleDefinition | None:
    return next((role for role in ROLE_DEFINITIONS if role.code == code), None)
