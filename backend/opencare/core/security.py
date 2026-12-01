# SPDX-License-Identifier: AGPL-3.0-or-later
"""Password, token di accesso, token di refresh e CSRF.

- Password: Argon2id con parametri OWASP (m=19 MiB, t=2, p=1).
- Access token: JWT HS256 di 15 minuti con chiave derivata dalla master key.
- Refresh token: stringa opaca da 256 bit; in database si conserva solo lo
  SHA-256, mai il valore in chiaro.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import string
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from opencare.core.ids import new_ulid

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=19_456,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

ACCESS_TOKEN_TYPE = "access"


# --------------------------------------------------------------------------
# Password
# --------------------------------------------------------------------------
def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> tuple[bool, bool]:
    """Restituisce (valida, necessita_rehash). Non solleva eccezioni."""
    try:
        _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False
    return True, _password_hasher.check_needs_rehash(password_hash)


def check_password_policy(
    password: str, *, username: str = "", min_length: int = 12
) -> str | None:
    """Restituisce il codice di errore della prima regola violata, o None."""
    if len(password) < min_length:
        return "auth.password_too_short"
    if username and password.strip().casefold() == username.strip().casefold():
        return "auth.password_equals_username"
    if username and username.casefold() in password.casefold():
        return "auth.password_contains_username"
    if len(set(password)) < 4:
        return "auth.password_too_simple"
    return None


# --------------------------------------------------------------------------
# JWT di accesso
# --------------------------------------------------------------------------
class TokenError(Exception):
    """Token assente, malformato, scaduto o di tipo errato."""

    def __init__(self, reason: Literal["expired", "invalid"]) -> None:
        super().__init__(reason)
        self.reason = reason


def permissions_hash(permissions: Iterable[str]) -> str:
    joined = "\n".join(sorted(permissions))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    key: bytes,
    subject: str,
    session_id: str,
    roles: Sequence[str],
    permissions: Iterable[str],
    ttl_minutes: int,
    now: datetime | None = None,
) -> tuple[str, int]:
    """Restituisce (token, secondi_di_validità)."""
    issued_at = int((now or datetime.now(UTC)).timestamp())
    expires_in = ttl_minutes * 60
    payload = {
        "sub": subject,
        "sid": session_id,
        "typ": ACCESS_TOKEN_TYPE,
        "roles": list(roles),
        "perms_hash": permissions_hash(permissions),
        "iat": issued_at,
        "exp": issued_at + expires_in,
        "jti": new_ulid(),
    }
    token = jwt.encode(payload, key, algorithm="HS256")
    return token, expires_in


def decode_access_token(token: str, key: bytes) -> dict:
    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=["HS256"],
            options={"require": ["sub", "sid", "exp", "iat", "typ"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("expired") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("invalid") from exc
    if payload.get("typ") != ACCESS_TOKEN_TYPE:
        raise TokenError("invalid")
    return payload


# --------------------------------------------------------------------------
# Refresh token e CSRF
# --------------------------------------------------------------------------
def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def secure_equals(left: str | None, right: str | None) -> bool:
    if not left or not right:
        return False
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def refresh_expiry(days: int, *, now: datetime | None = None) -> datetime:
    base = now or datetime.now(UTC)
    return (base + timedelta(days=days)).replace(tzinfo=None)


# --------------------------------------------------------------------------
# Username e password temporanee
# --------------------------------------------------------------------------
_USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")


def normalize_username(value: str) -> str:
    return value.strip().lower()


def is_valid_username(value: str) -> bool:
    return bool(_USERNAME_RE.match(value))


def normalize_structure_code(value: str) -> str:
    """Codice struttura: sempre maiuscolo, senza spazi ai bordi."""
    return value.strip().upper()


def generate_password(length: int = 16) -> str:
    """Password temporanea con almeno maiuscola, minuscola, cifra e simbolo."""
    alphabet = string.ascii_letters + string.digits + "!@#$%&*+-_"
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(char.islower() for char in candidate)
            and any(char.isupper() for char in candidate)
            and any(char.isdigit() for char in candidate)
            and any(not char.isalnum() for char in candidate)
        ):
            return candidate
