# SPDX-License-Identifier: AGPL-3.0-or-later
"""Statistiche aggregate ed export (docs/04 §15)."""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.config import Settings
from opencare.core.errors import AppError
from opencare.core.pdf import SimplePdfRenderer
from opencare.core.timeutil import utcnow
from opencare.domain.actor import Actor
from opencare.repositories.stats import StatsRepository

PDF_RENDERER = SimplePdfRenderer()


def _date(value: Any, default: date) -> date:
    if value is None or value == "":
        return default
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value))


class StatsService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        del settings
        self.session = session
        self.repo = StatsRepository(session)

    def _period(self, data: Mapping[str, Any]) -> tuple[datetime, datetime]:
        today = utcnow().date()
        start = _date(data.get("start"), today - timedelta(days=30))
        end = _date(data.get("end"), today)
        if end < start:
            raise AppError(422, "stats.period_invalid")
        return (
            datetime.combine(start, time.min),
            datetime.combine(end, time.max),
        )

    async def admissions(self, data: Mapping[str, Any]) -> dict:
        start, end = self._period(data)
        result = await self.repo.admissions(start=start, end=end)
        return {"period": {"start": start.date(), "end": end.date()}, **result}

    async def er(self, data: Mapping[str, Any]) -> dict:
        start, end = self._period(data)
        result = await self.repo.er(start=start, end=end)
        return {"period": {"start": start.date(), "end": end.date()}, **result}

    async def diagnoses(self, data: Mapping[str, Any]) -> dict:
        start, end = self._period(data)
        limit = int(data.get("limit") or 20)
        if not (1 <= limit <= 200):
            raise AppError(422, "stats.limit_invalid")
        rows = await self.repo.diagnoses(start=start, end=end, limit=limit)
        return {"period": {"start": start.date(), "end": end.date()}, "rows": rows}

    async def performance(self, data: Mapping[str, Any]) -> dict:
        start, end = self._period(data)
        return await self.repo.performance(start=start, end=end)

    async def mortality(self, data: Mapping[str, Any]) -> dict:
        start, end = self._period(data)
        result = await self.repo.mortality(start=start, end=end)
        return {"period": {"start": start.date(), "end": end.date()}, **result}

    async def export(
        self, *, actor: Actor, data: Mapping[str, Any]
    ) -> tuple[bytes, str, str]:
        del actor
        report = str(data.get("report") or "admissions").lower()
        fmt = str(data.get("format") or "csv").lower()
        if report == "admissions":
            payload = await self.admissions(data)
            headers = ["Reparto", "Ricoveri"]
            rows = [[row["name"], row["admissions"]] for row in payload["by_department"]]
            title = "Statistiche ricoveri"
        elif report == "diagnoses":
            payload = await self.diagnoses(data)
            headers = ["Sistema", "Codice", "Frequenza"]
            rows = [
                [row["coding_system"], row["code"], row["count"]]
                for row in payload["rows"]
            ]
            title = "Diagnosi più frequenti"
        elif report == "mortality":
            payload = await self.mortality(data)
            headers = ["Cartella", "Data dimissione", "Degenza"]
            rows = [
                [row["chart_number"], row["discharged_at"], row["los_days"]]
                for row in payload["cases"]
            ]
            title = "Registro mortalità"
        elif report == "er":
            payload = await self.er(data)
            headers = ["Stato", "Accessi"]
            rows = [[row["state"], row["count"]] for row in payload["by_state"]]
            title = "Statistiche pronto soccorso"
        else:
            raise AppError(422, "stats.report_invalid", {"report": report})
        if fmt == "csv":
            buffer = io.StringIO()
            writer = csv.writer(buffer, lineterminator="\n")
            writer.writerow(headers)
            writer.writerows(rows)
            filename = f"statistiche-{report}.csv"
            return buffer.getvalue().encode("utf-8"), "text/csv; charset=utf-8", filename
        if fmt == "pdf":
            lines = [
                f"Periodo: {payload['period']['start']} — {payload['period']['end']}",
                "",
                " | ".join(str(header) for header in headers),
            ]
            for row in rows:
                lines.append(" | ".join(str(cell) for cell in row))
            return (
                PDF_RENDERER.render(title=title, lines=lines, footer="OpenCare"),
                "application/pdf",
                f"statistiche-{report}.pdf",
            )
        raise AppError(
            422, "stats.format_not_available", {"format": fmt, "supported": ["csv", "pdf"]}
        )


__all__ = ["StatsService"]
