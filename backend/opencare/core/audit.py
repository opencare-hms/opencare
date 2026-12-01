# SPDX-License-Identifier: AGPL-3.0-or-later
"""Canonicalizzazione degli eventi di audit e catena di hash.

Formula (docs/01-architecture.md §10.2):

    hash_n = SHA256( hash_{n-1} || canonical_json(evento) )

``canonical_json`` è JSON con chiavi ordinate, separatori compatti, UTF-8 non
escapato. I campi dell'evento sono un insieme chiuso: la stessa funzione è usata
in scrittura e in verifica, così la catena è riproducibile riga per riga.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

GENESIS_HASH = "0" * 64

# Ordine irrilevante (json sort_keys), ma l'insieme è contrattuale.
AUDIT_FIELDS: tuple[str, ...] = (
    "id",
    "occurred_at",
    "actor_id",
    "actor_role",
    "action",
    "entity",
    "entity_id",
    "patient_id",
    "request_id",
    "ip",
    "user_agent",
    "reason",
    "break_glass_grant_id",
    "before_hash",
    "after_hash",
)


def canonical_event(values: Mapping[str, Any]) -> str:
    payload = {field: values.get(field) for field in AUDIT_FIELDS}
    return json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )


def compute_hash(prev_hash: str, canonical: str) -> str:
    return hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


def chain_hash(prev_hash: str, values: Mapping[str, Any]) -> str:
    return compute_hash(prev_hash, canonical_event(values))
