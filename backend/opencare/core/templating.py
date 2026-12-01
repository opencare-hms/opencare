# SPDX-License-Identifier: AGPL-3.0-or-later
"""Rendering dei modelli di documento (Jinja2 in sandbox).

I modelli sono configurazione amministrativa: vengono eseguiti in
``SandboxedEnvironment`` con variabili non definite come errore, così un
refuso nel modello non produce un documento incompleto. Il contesto contiene
solo dizionari, mai oggetti ORM.
"""

from __future__ import annotations

from typing import Any

from jinja2 import StrictUndefined
from jinja2.exceptions import TemplateError
from jinja2.sandbox import SandboxedEnvironment

from opencare.core.errors import AppError

_ENV = SandboxedEnvironment(autoescape=True, undefined=StrictUndefined)

AVAILABLE_VARIABLES: tuple[dict[str, str], ...] = (
    {"key": "patient.chart_number", "description": "Numero di cartella"},
    {"key": "patient.last_name", "description": "Cognome"},
    {"key": "patient.first_name", "description": "Nome"},
    {"key": "patient.full_name", "description": "Nome e cognome"},
    {"key": "patient.birth_date", "description": "Data di nascita (ISO)"},
    {"key": "patient.sex", "description": "Sesso"},
    {"key": "patient.birth_place", "description": "Luogo di nascita"},
    {"key": "patient.fiscal_code", "description": "Codice fiscale"},
    {"key": "organization.name", "description": "Denominazione del presidio"},
    {"key": "document.number", "description": "Protocollo del documento"},
    {"key": "document.kind", "description": "Tipo documento"},
    {"key": "today", "description": "Data odierna (ISO)"},
    {"key": "data.<campo>", "description": "Valore compilato nel documento"},
)


def render_document_html(
    *,
    body: str,
    header: str | None = None,
    footer: str | None = None,
    language: str = "it",
    title: str = "Documento",
    context: dict[str, Any],
) -> str:
    try:
        environment = _ENV.from_string(body)
        rendered_header = _ENV.from_string(header).render(**context) if header else ""
        rendered_footer = _ENV.from_string(footer).render(**context) if footer else ""
        rendered_body = environment.render(**context)
    except TemplateError as exc:
        raise AppError(
            422, "document.template_render_failed", {"detail": str(exc)[:200]}
        ) from exc
    return (
        "<!doctype html>\n"
        f'<html lang="{language}"><head><meta charset="utf-8">'
        f"<title>{title}</title></head><body>\n"
        f"<header>{rendered_header}</header>\n"
        f"{rendered_body}\n"
        f"<footer>{rendered_footer}</footer>\n"
        "</body></html>"
    )


def variables_from_schema(schema: Any) -> list[dict[str, Any]]:
    if not isinstance(schema, dict):
        return []
    raw = schema.get("variables")
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and item.get("key")]


def check_required_variables(
    variables: Any, data: dict[str, Any]
) -> None:
    items = (
        variables if isinstance(variables, list) else variables_from_schema(variables)
    )
    missing = [
        str(item["key"])
        for item in items
        if item.get("required") and not str(data.get(str(item["key"])) or "").strip()
    ]
    if missing:
        raise AppError(
            422, "document.variables_missing", {"fields": sorted(missing)}
        )


__all__ = [
    "AVAILABLE_VARIABLES",
    "check_required_variables",
    "render_document_html",
    "variables_from_schema",
]
