# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tipi comuni a tutte le risposte API."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, Field, PlainSerializer

from opencare.core.timeutil import iso_z

UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda value: iso_z(value), return_type=str, when_used="json"),
]

T = TypeVar("T")


class ErrorDetail(BaseModel):
    code: str
    params: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None
    details: list[dict[str, Any]] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Page(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None = None
    has_more: bool = False
