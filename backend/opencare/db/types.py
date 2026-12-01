# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tipi SQLAlchemy personalizzati: cifratura trasparente a livello di colonna."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from opencare.core.crypto import get_encryptor


class EncryptedString(TypeDecorator):
    """Colonna TEXT cifrata con AES-256-GCM.

    Il valore applicativo è sempre una stringa in chiaro; sul disco c'è solo il
    testo cifrato versionato (``v1.…``). ``aad`` lega il ciphertext alla colonna:
    copiare un valore cifrato in un'altra colonna lo rende indecifrabile.
    """

    impl = Text
    cache_ok = True

    def __init__(self, *args: Any, aad: str | None = None, **kwargs: Any) -> None:
        self.aad = aad or ""
        super().__init__(*args, **kwargs)

    def copy(self, **kw: Any) -> EncryptedString:
        return EncryptedString(aad=self.aad or None, **kw)

    def process_bind_param(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError(f"EncryptedString richiede str, ricevuto {type(value)!r}")
        return get_encryptor().encrypt(value, aad=self.aad)

    def process_result_value(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        return get_encryptor().decrypt(str(value), aad=self.aad)
