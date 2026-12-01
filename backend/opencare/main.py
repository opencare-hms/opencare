# SPDX-License-Identifier: AGPL-3.0-or-later
"""Entrypoint ASGI: ``uvicorn opencare.main:app``."""

from __future__ import annotations

from opencare.api.app import create_app

app = create_app()
