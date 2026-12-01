# SPDX-License-Identifier: AGPL-3.0-or-later
"""Errori applicativi indipendenti dal framework.

I service sollevano ``AppError`` con un codice stabile; lo strato API lo
converte nel formato ``{"error": {"code", "params", "request_id", "details"}}``
(vedi docs/04-api.md §1). Il backend non restituisce mai frasi già tradotte.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        params: Mapping[str, Any] | None = None,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.params: dict[str, Any] = dict(params or {})
        self.details = details or []

    def __repr__(self) -> str:  # pragma: no cover - solo diagnostica
        return f"AppError(status={self.status_code}, code={self.code!r})"


def unauthorized(code: str = "auth.invalid_token", **params: Any) -> AppError:
    return AppError(401, code, params)


def forbidden(code: str = "auth.forbidden", **params: Any) -> AppError:
    return AppError(403, code, params)
