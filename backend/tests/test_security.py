# SPDX-License-Identifier: AGPL-3.0-or-later
"""Argon2id, policy password, JWT e token opachi."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from opencare.core.security import (
    TokenError,
    check_password_policy,
    create_access_token,
    decode_access_token,
    generate_password,
    hash_password,
    hash_refresh_token,
    new_csrf_token,
    new_refresh_token,
    secure_equals,
    verify_password,
)

KEY = b"k" * 32


def test_argon2id_roundtrip() -> None:
    digest = hash_password("Password-2026!")
    assert digest.startswith("$argon2id$")
    valid, needs_rehash = verify_password(digest, "Password-2026!")
    assert valid is True
    assert needs_rehash is False


def test_wrong_password_is_rejected() -> None:
    digest = hash_password("Password-2026!")
    assert verify_password(digest, "password-2026!") == (False, False)


def test_invalid_hash_does_not_raise() -> None:
    assert verify_password("not-a-hash", "whatever") == (False, False)


@pytest.mark.parametrize(
    ("password", "expected"),
    [
        ("short", "auth.password_too_short"),
        ("AdminPassword-2026!", "auth.password_contains_username"),
        ("aaaaaaaaaaaa", "auth.password_too_simple"),
    ],
)
def test_password_policy(password: str, expected: str) -> None:
    assert check_password_policy(password, username="admin", min_length=12) == expected


def test_password_policy_accepts_strong_password() -> None:
    assert check_password_policy("Cartella-2026!", username="admin", min_length=12) is None


def test_generated_password_is_compliant() -> None:
    for _ in range(5):
        password = generate_password()
        assert len(password) == 16
        assert check_password_policy(password, min_length=12) is None


def test_access_token_roundtrip() -> None:
    token, expires_in = create_access_token(
        key=KEY,
        subject="01ABCDEFGHJKMNPQRSTVWXYZ0",
        session_id="01ABCDEFGHJKMNPQRSTVWXYZ1",
        roles=["admin"],
        permissions=["admin.audit.read"],
        ttl_minutes=15,
    )
    assert expires_in == 900
    payload = decode_access_token(token, KEY)
    assert payload["sub"] == "01ABCDEFGHJKMNPQRSTVWXYZ0"
    assert payload["sid"] == "01ABCDEFGHJKMNPQRSTVWXYZ1"
    assert payload["typ"] == "access"


def test_expired_token_reports_expired() -> None:
    token, _ = create_access_token(
        key=KEY,
        subject="user",
        session_id="session",
        roles=[],
        permissions=[],
        ttl_minutes=1,
        now=datetime.now(UTC) - timedelta(minutes=5),
    )
    with pytest.raises(TokenError) as exc:
        decode_access_token(token, KEY)
    assert exc.value.reason == "expired"


def test_token_signed_with_other_key_is_invalid() -> None:
    token, _ = create_access_token(
        key=KEY,
        subject="user",
        session_id="session",
        roles=[],
        permissions=[],
        ttl_minutes=15,
    )
    with pytest.raises(TokenError) as exc:
        decode_access_token(token, b"x" * 32)
    assert exc.value.reason == "invalid"


def test_refresh_tokens_are_opaque_and_hashed() -> None:
    first = new_refresh_token()
    second = new_refresh_token()
    assert first != second
    assert len(first) >= 43
    assert hash_refresh_token(first) == hash_refresh_token(first)
    assert hash_refresh_token(first) != hash_refresh_token(second)
    assert first not in hash_refresh_token(first)


def test_csrf_tokens_and_secure_equals() -> None:
    token = new_csrf_token()
    assert secure_equals(token, token)
    assert not secure_equals(token, token + "x")
    assert not secure_equals(None, token)
