#!/usr/bin/env python
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Benchmark della ricerca pazienti su un database di prova (criterio Fase 2).

Genera anagrafiche fittizie, costruisce lo schema reale con Alembic e misura la
latenza del backend ``SqlitePatientSearchBackend`` con l'indice FTS5 trigram.

    cd opencare-v2/backend
    .venv/Scripts/python -m scripts.benchmark_patient_search --rows 500000

Il database è temporaneo e viene rimosso al termine (``--keep`` lo conserva).
Le misure non includono la scrittura di audit della API: misurano il costo
della ricerca pura, che è ciò che il criterio "< 300 ms" richiede.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import random
import sqlite3
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config

from opencare.core.config import Settings
from opencare.core.crypto import Encryptor, KeyRing, configure_crypto
from opencare.core.ids import new_ulid
from opencare.db.patient_search import PATIENT_FTS_TRIGGERS
from opencare.db.session import Database
from opencare.domain.patient import build_search_normalized
from opencare.search.patient_search import (
    PatientSearchQuery,
    SqlitePatientSearchBackend,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
BENCH_KEY = base64.b64encode(b"b" * 32).decode("ascii")

SURNAMES = (
    "Rossi", "Russo", "Ferrari", "Esposito", "Bianchi", "Romano", "Colombo",
    "Ricci", "Marino", "Greco", "Bruno", "Gallo", "Conti", "De Luca", "Mancini",
    "Costa", "Giordano", "Rizzo", "Lombardi", "Moretti", "Barbieri", "Fontana",
    "Santoro", "Mariani", "Rinaldi", "Caruso", "Ferrara", "Galli", "Martini",
    "Leone", "Longo", "Gentile", "Martinelli", "Vitale", "Lombardo", "Serra",
    "Coppola", "De Santis", "D'Angelo", "Marchetti", "Parisi", "Villa",
    "Conte", "Ferraro", "Ferri", "Fabbri", "Bianco", "Marini", "Grasso",
    "Valentini", "Messina", "Sala", "De Angelis", "Gatti", "Pellegrini",
    "Palumbo", "Sanna", "Farina", "Rizzi", "Monti",
)
FIRST_NAMES = (
    "Mario", "Giuseppe", "Giovanni", "Antonio", "Francesco", "Luigi", "Angelo",
    "Vincenzo", "Pietro", "Salvatore", "Carlo", "Franco", "Domenico", "Bruno",
    "Paolo", "Michele", "Giorgio", "Aldo", "Sergio", "Luciano",
    "Maria", "Anna", "Giuseppina", "Rosa", "Angela", "Giovanna", "Teresa",
    "Lucia", "Carmela", "Caterina", "Francesca", "Anna Maria", "Antonietta",
    "Carla", "Elena", "Concetta", "Rita", "Margherita", "Silvia", "Chiara",
)
BLOOD_GROUPS = ("0+", "0-", "A+", "A-", "B+", "B-", "AB+", "AB-", None)

QUERIES = (
    ("cognome comune", "Rossi"),
    ("cognome + nome", "Rossi Mario"),
    ("prefisso 4 caratteri", "Ferr"),
    ("nome comune", "Giuseppe"),
    ("sottostringa interna", "ontan"),
)


def _database_url(path: Path) -> str:
    return f"sqlite+aiosqlite:///{path.as_posix()}"


def _settings(path: Path) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        master_key=BENCH_KEY,
        database_url=_database_url(path),
    )


def _migrate(path: Path, settings: Settings) -> None:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.attributes["settings"] = settings
    config.attributes["sqlalchemy_url"] = settings.database_url
    command.upgrade(config, "head")


def _rows(count: int):
    rng = random.Random(20261125)
    today = date.today()
    for index in range(count):
        surname = SURNAMES[index % len(SURNAMES)]
        first_name = FIRST_NAMES[(index // len(SURNAMES)) % len(FIRST_NAMES)]
        birth = today - timedelta(days=rng.randint(1, 100 * 365))
        sex = "M" if first_name in FIRST_NAMES[:20] else "F"
        created = "2026-01-01 00:00:00"
        yield (
            new_ulid(),
            f"CART-{index:06d}",
            surname,
            first_name,
            f"{build_search_normalized(surname, first_name)}",
            birth.isoformat(),
            sex,
            rng.choice(BLOOD_GROUPS),
            "ACTIVE",
            1,
            0,
            1,
            "BENCHMARK-USER",
            created,
            created,
        )


def _load(path: Path, rows: int) -> None:
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA journal_mode=OFF")
    connection.execute("PRAGMA synchronous=OFF")
    connection.execute("PRAGMA foreign_keys=OFF")
    connection.execute("PRAGMA cache_size=-200000")
    for name, _ddl in PATIENT_FTS_TRIGGERS:
        connection.execute(f"DROP TRIGGER IF EXISTS {name}")

    sql = (
        "INSERT INTO patients (id, chart_number, last_name, first_name, "
        "search_normalized, birth_date, sex, blood_group, status, "
        "identity_confirmed, is_provisional, version, created_by, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )
    started = time.perf_counter()
    batch: list[tuple] = []
    for row in _rows(rows):
        batch.append(row)
        if len(batch) >= 5000:
            connection.executemany(sql, batch)
            batch.clear()
    if batch:
        connection.executemany(sql, batch)
    connection.commit()
    insert_seconds = time.perf_counter() - started

    started = time.perf_counter()
    connection.execute("INSERT INTO patient_fts(patient_fts) VALUES ('rebuild')")
    for _name, ddl in PATIENT_FTS_TRIGGERS:
        connection.execute(ddl.strip())
    connection.commit()
    index_seconds = time.perf_counter() - started
    connection.close()
    print(
        f"Caricamento: {rows} anagrafiche in {insert_seconds:.1f}s, "
        f"indice FTS ricostruito in {index_seconds:.1f}s"
    )


async def _measure(
    settings: Settings, queries: tuple[tuple[str, str], ...], repeats: int
) -> list[dict]:
    database = Database(settings)
    results: list[dict] = []
    try:
        async with database.session() as session:
            backend = SqlitePatientSearchBackend(session)
            for label, query in queries:
                request = PatientSearchQuery(q=query, limit=25)
                for _ in range(3):
                    await backend.search(request)
                durations: list[float] = []
                hits = 0
                for _ in range(repeats):
                    started = time.perf_counter()
                    result = await backend.search(request)
                    durations.append((time.perf_counter() - started) * 1000)
                    hits = len(result.items)
                durations.sort()
                results.append(
                    {
                        "query": label,
                        "text": query,
                        "hits": hits,
                        "median_ms": round(statistics.median(durations), 1),
                        "p95_ms": round(durations[int(len(durations) * 0.95) - 1], 1),
                        "max_ms": round(durations[-1], 1),
                    }
                )
    finally:
        await database.dispose()
    return results


def _cleanup(directory: Path, path: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{path}{suffix}")
        if candidate.exists():
            candidate.unlink()
    directory.rmdir()


def _report(rows: int, repeats: int, results: list[dict]) -> int:
    print("")
    print(f"{'query':<26}{'testo':<18}{'hit':>5}{'mediana':>10}{'p95':>9}{'max':>9}")
    for row in results:
        print(
            f"{row['query']:<26}{row['text']:<18}{row['hits']:>5}"
            f"{row['median_ms']:>9.1f}ms{row['p95_ms']:>8.1f}ms{row['max_ms']:>8.1f}ms"
        )

    worst = max(row["p95_ms"] for row in results)
    verdict = "OK" if worst < 300 else "OLTRE IL TARGET"
    print("")
    print(f"Peggiore p95: {worst:.1f} ms su {rows} anagrafiche -> {verdict} (target < 300 ms)")
    print(json.dumps({"rows": rows, "repeats": repeats, "results": results}))
    return 0 if worst < 300 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    if args.rows < 1000:
        parser.error("--rows deve essere almeno 1000")

    directory = Path(tempfile.mkdtemp(prefix="opencare-benchmark-"))
    path = directory / "patients.db"
    settings = _settings(path)
    configure_crypto(Encryptor(KeyRing.from_base64(BENCH_KEY)))
    try:
        # Alembic esegue env.py con asyncio.run(): va invocato fuori dal loop.
        _migrate(path, settings)
        _load(path, args.rows)
        results = asyncio.run(_measure(settings, QUERIES, args.repeats))
    finally:
        if args.keep:
            print(f"Database conservato in {path}")
        else:
            _cleanup(directory, path)
    return _report(args.rows, args.repeats, results)


if __name__ == "__main__":
    sys.exit(main())
