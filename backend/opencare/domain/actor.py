# SPDX-License-Identifier: AGPL-3.0-or-later
"""Attore di un'operazione, per l'attribuzione nell'audit log."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Actor:
    user_id: str | None
    role: str | None = None
    ip: str | None = None
    user_agent: str | None = None
    request_id: str | None = None

    @classmethod
    def anonymous(
        cls,
        *,
        ip: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> Actor:
        return cls(None, None, ip, user_agent, request_id)
