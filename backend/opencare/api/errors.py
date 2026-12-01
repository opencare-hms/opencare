# SPDX-License-Identifier: AGPL-3.0-or-later
"""Formato uniforme degli errori (docs/04-api.md §1)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from opencare.core.errors import AppError

logger = logging.getLogger("opencare.api")


def error_body(
    code: str,
    *,
    params: dict[str, Any] | None = None,
    request_id: str | None = None,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "params": params or {},
            "request_id": request_id,
            "details": details or [],
        }
    }


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(
                exc.code,
                params=exc.params,
                request_id=_request_id(request),
                details=exc.details,
            ),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "loc": [str(part) for part in error.get("loc", ())],
                "type": error.get("type", "value_error"),
                "msg": error.get("msg", ""),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=400,
            content=error_body(
                "request.invalid", request_id=_request_id(request), details=details
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = {
            404: "request.not_found",
            405: "request.method_not_allowed",
        }.get(exc.status_code, "request.http_error")
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(
                code,
                params={"status": exc.status_code},
                request_id=_request_id(request),
            ),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content=error_body("internal.error", request_id=_request_id(request)),
        )
