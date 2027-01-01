# SPDX-License-Identifier: AGPL-3.0-or-later
"""Categorie aggiuntive di referti e lettere: appuntamenti e farmaci.

I farmaci si scelgono dal catalogo della farmacia (``pharmacy_items``); gli
appuntamenti sono voci con data, ora e descrizione. I dati sono salvati nel
JSON del contenuto del referto / del documento, senza tabelle aggiuntive.
"""

from __future__ import annotations

import html as html_lib
from collections.abc import Mapping
from typing import Any

MAX_ITEMS = 50


def normalize_appointments(value: Any) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    if not isinstance(value, list):
        return result
    for item in value:
        if not isinstance(item, Mapping):
            continue
        description = str(item.get("description") or "").strip()[:200]
        if not description:
            continue
        result.append(
            {
                "date": str(item.get("date") or "").strip()[:10],
                "time": str(item.get("time") or "").strip()[:5],
                "description": description,
            }
        )
        if len(result) >= MAX_ITEMS:
            break
    return result


def normalize_drugs(value: Any) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if not isinstance(value, list):
        return result
    for item in value:
        if not isinstance(item, Mapping):
            continue
        name = str(item.get("name") or "").strip()[:200]
        if not name:
            continue
        quantity_raw = item.get("quantity")
        try:
            quantity = max(1, min(9999, int(quantity_raw)))
        except (TypeError, ValueError):
            quantity = 1
        result.append(
            {
                "code": str(item.get("code") or "").strip()[:32],
                "name": name,
                "unit": str(item.get("unit") or "").strip()[:24],
                "dosage": str(item.get("dosage") or "").strip()[:120],
                "quantity": quantity,
            }
        )
        if len(result) >= MAX_ITEMS:
            break
    return result


def extras_sections(content: Mapping[str, Any] | None) -> list[tuple[str, str]]:
    """Sezioni testuali per appuntamenti e farmaci, usate nel PDF."""
    raw = content or {}
    sections: list[tuple[str, str]] = []
    appointments = normalize_appointments(raw.get("appointments"))
    if appointments:
        lines = []
        for item in appointments:
            when = " ".join(
                part for part in (item["date"], item["time"]) if part
            )
            lines.append(f"{when} — {item['description']}" if when else item["description"])
        sections.append(("Prossimi appuntamenti", "\n".join(lines)))
    drugs = normalize_drugs(raw.get("drugs"))
    if drugs:
        lines = []
        for item in drugs:
            label = item["name"]
            details = []
            if item["dosage"]:
                details.append(item["dosage"])
            details.append(f"quantità {item['quantity']} {item['unit']}".strip())
            lines.append(f"{label} — {'; '.join(details)}")
        sections.append(("Farmaci", "\n".join(lines)))
    return sections


def render_extras_html(content: Mapping[str, Any] | None) -> str:
    """Blocco HTML da aggiungere ai documenti (lettere di dimissione)."""
    blocks: list[str] = []
    appointments = normalize_appointments((content or {}).get("appointments"))
    if appointments:
        rows = "".join(
            "<li>"
            + html_lib.escape(" ".join(p for p in (item["date"], item["time"]) if p))
            + (" — " if (item["date"] or item["time"]) else "")
            + html_lib.escape(item["description"])
            + "</li>"
            for item in appointments
        )
        blocks.append(f"<h2>Prossimi appuntamenti</h2><ul>{rows}</ul>")
    drugs = normalize_drugs((content or {}).get("drugs"))
    if drugs:
        rows = "".join(
            "<li>"
            + html_lib.escape(item["name"])
            + (
                f" — {html_lib.escape(item['dosage'])}"
                if item["dosage"]
                else ""
            )
            + html_lib.escape(f" (quantità {item['quantity']} {item['unit']})".replace(" )", ")"))
            + "</li>"
            for item in drugs
        )
        blocks.append(f"<h2>Farmaci</h2><ul>{rows}</ul>")
    return "".join(blocks)


__all__ = [
    "extras_sections",
    "normalize_appointments",
    "normalize_drugs",
    "render_extras_html",
]
