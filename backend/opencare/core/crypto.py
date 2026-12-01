# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cifratura a riposo per colonna e blind index.

- AES-256-GCM con nonce casuale di 12 byte per ogni valore cifrato.
- Chiavi derivate con HKDF-SHA256 dalla master key, con etichette distinte per
  cifratura e blind index (compromissione di una chiave derivata non espone
  l'altra).
- Blind index: HMAC-SHA256 su valore normalizzato, per ricerche di uguaglianza
  su codici fiscali, tessere, STP/ENI ed email senza conservare il valore.
- Formato del testo cifrato: ``v1.<base64url(nonce || ciphertext || tag)>``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Final

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

CIPHERTEXT_PREFIX: Final = "v1."
_NONCE_BYTES = 12
_SEPARATORS = re.compile(r"[\s\-_.:/\\]+")


@dataclass(frozen=True)
class KeyRing:
    """Materiale crittografico radice dell'installazione."""

    master_key: bytes

    @classmethod
    def from_base64(cls, value: str) -> KeyRing:
        raw = base64.b64decode(value.strip(), validate=True)
        if len(raw) != 32:
            raise ValueError("master key must be 32 bytes")
        return cls(master_key=raw)

    def derive(self, label: str) -> bytes:
        return derive_key(self.master_key, label)


@lru_cache(maxsize=64)
def derive_key(master_key: bytes, label: str) -> bytes:
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"opencare-kdf-v1",
        info=label.encode("utf-8"),
    )
    return hkdf.derive(master_key)


def normalize_identifier(value: str) -> str:
    """Normalizzazione per codici fiscali, tessere, STP/ENI: maiuscolo, senza separatori."""
    return _SEPARATORS.sub("", value).upper()


def normalize_email(value: str) -> str:
    return value.strip().lower()


class Encryptor:
    """Cifratura simmetrica autenticata e calcolo dei blind index."""

    def __init__(self, keyring: KeyRing) -> None:
        self._encryption_key = keyring.derive("column-encryption")
        self._search_key = keyring.derive("blind-index")

    # -- cifratura --------------------------------------------------------
    def encrypt(self, plaintext: str, *, aad: str | bytes | None = None) -> str:
        if not isinstance(plaintext, str):
            raise TypeError("plaintext must be str")
        nonce = os.urandom(_NONCE_BYTES)
        additional = _aad_bytes(aad)
        ciphertext = AESGCM(self._encryption_key).encrypt(
            nonce, plaintext.encode("utf-8"), additional
        )
        return CIPHERTEXT_PREFIX + base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")

    def decrypt(self, token: str, *, aad: str | bytes | None = None) -> str:
        if not token.startswith(CIPHERTEXT_PREFIX):
            raise ValueError("unsupported ciphertext format")
        raw = base64.urlsafe_b64decode(token[len(CIPHERTEXT_PREFIX) :].encode("ascii"))
        if len(raw) <= _NONCE_BYTES:
            raise ValueError("ciphertext too short")
        nonce, ciphertext = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
        plaintext = AESGCM(self._encryption_key).decrypt(
            nonce, ciphertext, _aad_bytes(aad)
        )
        return plaintext.decode("utf-8")

    # -- blind index ------------------------------------------------------
    def blind_index(self, value: str) -> str:
        normalized = normalize_identifier(value)
        return hmac.new(
            self._search_key, normalized.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def blind_index_email(self, value: str) -> str:
        normalized = normalize_email(value)
        return hmac.new(
            self._search_key, normalized.encode("utf-8"), hashlib.sha256
        ).hexdigest()


def _aad_bytes(aad: str | bytes | None) -> bytes:
    if aad is None:
        return b""
    if isinstance(aad, bytes):
        return aad
    return aad.encode("utf-8")


_encryptor: Encryptor | None = None


def configure_crypto(encryptor: Encryptor) -> None:
    """Installa il keyring di processo (chiamato all'avvio di app e CLI)."""
    global _encryptor
    _encryptor = encryptor


def get_encryptor() -> Encryptor:
    if _encryptor is None:
        raise RuntimeError(
            "crypto non configurata: chiamare configure_crypto() prima dell'uso"
        )
    return _encryptor
