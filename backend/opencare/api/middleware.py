# SPDX-License-Identifier: AGPL-3.0-or-later
"""Middleware trasversali: request id, header di sicurezza, controllo Origin."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from opencare.api.errors import error_body
from opencare.core.config import Settings
from opencare.core.ids import new_ulid

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or new_ulid()
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        for name, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response


class OriginCheckMiddleware(BaseHTTPMiddleware):
    """Rifiuta mutazioni provenienti da origini non configurate.

    Il controllo si applica solo se il browser invia ``Origin``: le chiamate
    server-to-server (script, test, integrazioni) non sono bloccate da CSRF.
    """

    def __init__(self, app, settings: Settings) -> None:  # noqa: ANN001
        super().__init__(app)
        self.allowed_origins = frozenset(settings.allowed_origins)

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin and origin not in self.allowed_origins:
                return JSONResponse(
                    status_code=403,
                    content=error_body(
                        "auth.origin_forbidden",
                        request_id=getattr(request.state, "request_id", None),
                    ),
                )
        return await call_next(request)
