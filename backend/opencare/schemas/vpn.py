# SPDX-License-Identifier: AGPL-3.0-or-later
"""Schemi del portale VPN."""

from __future__ import annotations

from pydantic import BaseModel, Field


class VpnLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class VpnLoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
    full_name: str
    structure: str


class VpnConfigOut(BaseModel):
    device: str
    filename: str
    config: str
    qr_svg: str
