# SPDX-License-Identifier: AGPL-3.0-or-later
"""Engine SQLite, PRAGMA e sessioni asincrone.

Scelte (docs/01-architecture.md §8, ADR-02/ADR-04):

- WAL per lettori concorrenti e un solo writer.
- ``isolation_level="IMMEDIATE"`` sul driver: la transazione di scrittura prende
  subito il lock riservato, evitando l'upgrade tardivo da read a write e i
  conseguenti ``SQLITE_BUSY``.
- ``busy_timeout`` 5 s, ``foreign_keys=ON`` su ogni connessione.
- ``NullPool``: ogni sessione prende una connessione dedicata; il file è unico e
  il costo di apertura su SQLite è trascurabile.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy import event, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from opencare.core.config import Settings

PRAGMAS: tuple[str, ...] = (
    "PRAGMA journal_mode=WAL",
    "PRAGMA synchronous=NORMAL",
    "PRAGMA foreign_keys=ON",
    "PRAGMA busy_timeout=5000",
    "PRAGMA temp_store=MEMORY",
    "PRAGMA cache_size=-64000",
    "PRAGMA mmap_size=268435456",
    "PRAGMA wal_autocheckpoint=1000",
)


def ensure_sqlite_directory(database_url: str) -> None:
    """Crea la cartella del file SQLite, se manca (usato anche da Alembic)."""
    parsed = make_url(database_url)
    if parsed.get_backend_name() != "sqlite":
        return
    database = parsed.database
    if not database or database == ":memory:":
        return
    Path(database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


class Database:
    """Contenitore di engine e session factory per una configurazione."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._url = make_url(settings.database_url)
        ensure_sqlite_directory(settings.database_url)
        self.engine = create_async_engine(
            settings.database_url,
            echo=False,
            poolclass=NullPool,
            connect_args={"timeout": 5, "isolation_level": "IMMEDIATE"},
        )
        event.listen(self.engine.sync_engine, "connect", self._on_connect)
        self.session_factory = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
            autoflush=False,
        )

    def _ensure_sqlite_directory(self) -> None:
        if self._url.get_backend_name() != "sqlite":
            return
        database = self._url.database
        if not database or database == ":memory:":
            return
        Path(database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _on_connect(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        try:
            for pragma in PRAGMAS:
                cursor.execute(pragma)
        finally:
            cursor.close()

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        session = self.session_factory()
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise
        finally:
            await session.close()

    async def dispose(self) -> None:
        await self.engine.dispose()
