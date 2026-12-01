# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ricerca pazienti dietro l'interfaccia ``PatientSearchBackend`` (ADR-19).

L'implementazione SQLite combina:

- FTS5 trigram su cognome/nome/alias per la ricerca per sottostringa;
- blind index HMAC per la corrispondenza esatta su codice fiscale, tessera
  sanitaria, STP ed ENI (i valori in chiaro non sono interrogabili);
- ``search_normalized`` per query più corte di tre caratteri e per il
  prefisso del cognome.

Un'adapter PostgreSQL (``pg_trgm``) potrà sostituire questa classe senza
toccare service e API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from opencare.core.crypto import get_encryptor
from opencare.db.models import Patient
from opencare.domain.patient import normalize_text


@dataclass(frozen=True)
class PatientSearchQuery:
    q: str | None = None
    sex: str | None = None
    birth_year: int | None = None
    status: str | None = None
    include_merged: bool = False
    cursor: str | None = None
    limit: int = 25


@dataclass(frozen=True)
class PatientSearchResult:
    items: list[Patient] = field(default_factory=list)
    has_more: bool = False


class PatientSearchBackend(Protocol):
    async def search(self, query: PatientSearchQuery) -> PatientSearchResult: ...


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _fts_expression(terms: list[str]) -> str | None:
    usable = [term for term in terms if len(term) >= 3]
    if not usable:
        return None
    return " AND ".join('"' + term.replace('"', '""') + '"' for term in usable)


class SqlitePatientSearchBackend:
    """Ricerca su SQLite: indice normalizzato + FTS5 trigram."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search(self, query: PatientSearchQuery) -> PatientSearchResult:
        raw = (query.q or "").strip()
        if raw:
            ids = await self._matching_ids(query, raw)
        else:
            ids = await self._filter_ids(query)

        has_more = len(ids) > query.limit
        visible = ids[: query.limit]
        if not visible:
            return PatientSearchResult(items=[], has_more=False)

        rows = await self.session.scalars(select(Patient).where(Patient.id.in_(visible)))
        by_id = {patient.id: patient for patient in rows.all()}
        ordered = [by_id[patient_id] for patient_id in visible if patient_id in by_id]
        return PatientSearchResult(items=ordered, has_more=has_more)

    # -- interni ----------------------------------------------------------
    def _base_conditions(self, query: PatientSearchQuery) -> tuple[list[str], dict]:
        conditions: list[str] = []
        params: dict[str, object] = {}
        if query.status:
            conditions.append("p.status = :status")
            params["status"] = query.status
        elif query.include_merged:
            conditions.append("p.status <> 'ANONYMIZED'")
        else:
            conditions.append("p.status NOT IN ('MERGED', 'ANONYMIZED')")
        if query.sex:
            conditions.append("p.sex = :sex")
            params["sex"] = query.sex
        if query.birth_year:
            conditions.append("p.birth_date >= :year_from AND p.birth_date < :year_to")
            params["year_from"] = f"{query.birth_year:04d}-01-01"
            params["year_to"] = f"{query.birth_year + 1:04d}-01-01"
        if query.cursor:
            conditions.append("p.id < :cursor")
            params["cursor"] = query.cursor
        return conditions, params

    async def _matching_ids(self, query: PatientSearchQuery, raw: str) -> list[str]:
        conditions, params = self._base_conditions(query)
        params["limit"] = query.limit + 1
        terms = [term for term in normalize_text(raw).split(" ") if term]
        expression = _fts_expression(terms)
        identifier_ids = await self._identifier_ids(raw, query.limit + 1)

        ids: list[str] = []
        if expression is not None:
            conditions.append("patient_fts MATCH :fts")
            params["fts"] = expression
            short_terms = [term for term in terms if len(term) < 3]
            for index, term in enumerate(short_terms):
                key = f"short_{index}"
                conditions.append(f"p.search_normalized LIKE :{key} ESCAPE '\\'")
                params[key] = f"%{_escape_like(term)}%"
            sql = (
                "SELECT p.id FROM patient_fts JOIN patients p ON p.rowid = patient_fts.rowid "
                f"WHERE {' AND '.join(conditions)} ORDER BY p.id DESC LIMIT :limit"
            )
            result = await self.session.execute(text(sql), params)
            ids = [str(row[0]) for row in result.all()]

        # Corrispondenza esatta su identificatori: sempre in testa ai risultati.
        merged = identifier_ids + [value for value in ids if value not in identifier_ids]
        if merged:
            return merged[: query.limit + 1]

        return await self._like_ids(query, terms)

    async def _identifier_ids(self, raw: str, limit: int) -> list[str]:
        encryptor = get_encryptor()
        values = {
            "fiscal": encryptor.blind_index(raw),
            "health": encryptor.blind_index(raw),
            "stp": encryptor.blind_index(raw),
            "eni": encryptor.blind_index(raw),
        }
        stmt = (
            select(Patient.id)
            .where(
                Patient.status.in_(("ACTIVE", "DECEASED")),
                or_(
                    Patient.fiscal_code_bidx == values["fiscal"],
                    Patient.health_card_bidx == values["health"],
                    Patient.stp_code_bidx == values["stp"],
                    Patient.eni_code_bidx == values["eni"],
                ),
            )
            .order_by(Patient.id.desc())
            .limit(limit)
        )
        return [str(value) for value in (await self.session.scalars(stmt)).all()]

    async def _like_ids(
        self, query: PatientSearchQuery, terms: list[str]
    ) -> list[str]:
        """Fallback per query di 1–2 caratteri: prefisso su nome normalizzato."""
        conditions, params = self._base_conditions(query)
        where = " AND ".join(conditions)
        params["limit"] = query.limit + 1
        clauses = []
        if terms:
            clauses.append("p.search_normalized LIKE :pattern ESCAPE '\\'")
            params["pattern"] = f"{_escape_like(' '.join(terms))}%"
        normalized = normalize_text(query.q or "")
        if normalized:
            clauses.append("p.chart_number LIKE :chart ESCAPE '\\'")
            params["chart"] = f"%{_escape_like(normalized.upper())}%"
            clauses.append("p.provisional_code LIKE :provisional ESCAPE '\\'")
            params["provisional"] = f"%{_escape_like(normalized.upper())}%"
        if not clauses:
            return []
        sql = (
            "SELECT p.id FROM patients p WHERE "
            f"{where} AND ({' OR '.join(clauses)}) ORDER BY p.id DESC LIMIT :limit"
        )
        result = await self.session.execute(text(sql), params)
        return [str(row[0]) for row in result.all()]

    async def _filter_ids(self, query: PatientSearchQuery) -> list[str]:
        conditions, params = self._base_conditions(query)
        params["limit"] = query.limit + 1
        sql = (
            "SELECT p.id FROM patients p WHERE "
            f"{' AND '.join(conditions)} ORDER BY p.id DESC LIMIT :limit"
        )
        result = await self.session.execute(text(sql), params)
        return [str(row[0]) for row in result.all()]
