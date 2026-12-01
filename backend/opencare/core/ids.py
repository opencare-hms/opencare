# SPDX-License-Identifier: AGPL-3.0-or-later
"""Identificatori ULID.

ULID = 48 bit di timestamp in millisecondi + 80 bit casuali, codificati in
Crockford Base32 (26 caratteri). Sono ordinabili nel tempo, quindi adatti a
paginazione con cursore e a chiavi primarie esposte al client (nessun contatore
sequenziale leggibile).
"""

from __future__ import annotations

import re
import secrets
import time

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ULID_LENGTH = 26
_ULID_RE = re.compile(r"^[0-9A-HJKMNP-TV-Z]{26}$")

_TIMESTAMP_BITS = 48
_RANDOM_BITS = 80


def _encode(value: int, length: int) -> str:
    chars: list[str] = []
    for _ in range(length):
        chars.append(ALPHABET[value & 0x1F])
        value >>= 5
    return "".join(reversed(chars))


def _decode(text: str) -> int:
    value = 0
    for char in text:
        value = (value << 5) | ALPHABET.index(char)
    return value


def new_ulid() -> str:
    """Genera un ULID monotonico rispetto al tempo (non strettamente)."""
    timestamp_ms = (time.time_ns() // 1_000_000) & ((1 << _TIMESTAMP_BITS) - 1)
    value = (timestamp_ms << _RANDOM_BITS) | secrets.randbits(_RANDOM_BITS)
    return _encode(value, ULID_LENGTH)


def is_ulid(value: str) -> bool:
    return bool(value) and bool(_ULID_RE.match(value))


def ulid_timestamp_ms(value: str) -> int:
    """Estrae il timestamp (ms epoch) da un ULID; solleva ValueError se invalido."""
    if not is_ulid(value):
        raise ValueError("invalid ULID")
    return _decode(value[:10])
