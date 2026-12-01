# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cifratura a riposo e blind index."""

from __future__ import annotations

import base64

import pytest
from cryptography.exceptions import InvalidTag

from opencare.core.crypto import (
    Encryptor,
    KeyRing,
    derive_key,
    normalize_email,
    normalize_identifier,
)

KEY_ONE = base64.b64encode(b"a" * 32).decode("ascii")
KEY_TWO = base64.b64encode(b"b" * 32).decode("ascii")


def encryptor(key: str = KEY_ONE) -> Encryptor:
    return Encryptor(KeyRing.from_base64(key))


def test_roundtrip_preserves_unicode_and_empty() -> None:
    crypto = encryptor()
    for value in ["Mario Rossi", "Città di Àosta — così", "", "1234567890"]:
        token = crypto.encrypt(value)
        assert token.startswith("v1.")
        assert crypto.decrypt(token) == value


def test_ciphertext_is_randomized() -> None:
    crypto = encryptor()
    assert crypto.encrypt("stesso valore") != crypto.encrypt("stesso valore")


def test_aad_binds_ciphertext_to_its_column() -> None:
    crypto = encryptor()
    token = crypto.encrypt("mario@example.it", aad="users.email")
    assert crypto.decrypt(token, aad="users.email") == "mario@example.it"
    with pytest.raises(InvalidTag):
        crypto.decrypt(token, aad="users.phone")


def test_tampered_ciphertext_is_rejected() -> None:
    crypto = encryptor()
    token = crypto.encrypt("valore sensibile")
    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")
    with pytest.raises((InvalidTag, ValueError)):
        crypto.decrypt(tampered)


def test_wrong_key_cannot_decrypt() -> None:
    token = encryptor(KEY_ONE).encrypt("segreto")
    with pytest.raises(InvalidTag):
        encryptor(KEY_TWO).decrypt(token)


def test_blind_index_is_normalized_and_stable() -> None:
    crypto = encryptor()
    assert crypto.blind_index("RSS MRA 80A01 H501U") == crypto.blind_index(
        "rssmra80a01h501u"
    )
    assert crypto.blind_index("RSSMRA80A01H501U") != crypto.blind_index("RSSMRA80A01H501X")


def test_blind_index_depends_on_master_key() -> None:
    assert encryptor(KEY_ONE).blind_index("1234567890") != encryptor(
        KEY_TWO
    ).blind_index("1234567890")


def test_blind_index_email_is_case_insensitive() -> None:
    crypto = encryptor()
    assert crypto.blind_index_email("Mario.Rossi@Example.IT") == crypto.blind_index_email(
        "mario.rossi@example.it"
    )


def test_derived_keys_are_domain_separated() -> None:
    master = KeyRing.from_base64(KEY_ONE).master_key
    assert derive_key(master, "column-encryption") != derive_key(master, "blind-index")


def test_normalizers() -> None:
    assert normalize_identifier("  ab-cd ef ") == "ABCDEF"
    assert normalize_email("  Mario@Example.IT ") == "mario@example.it"
