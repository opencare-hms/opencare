# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ambiente Alembic asincrono."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from opencare.core.config import Settings
from opencare.db import models  # noqa: F401  (registra i modelli)
from opencare.db.base import Base
from opencare.db.session import ensure_sqlite_directory

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(object_, name, type_, reflected, compare_to):  # noqa: ANN001, ARG001
    """Esclude dall'autogenerate le tabelle virtuali FTS e le loro ombre."""
    if type_ == "table" and name.startswith("patient_fts"):
        return False
    return True


def _database_url() -> str:
    explicit = config.attributes.get("sqlalchemy_url")
    if explicit:
        return str(explicit)
    settings = config.attributes.get("settings")
    if settings is None:
        settings = Settings()
    return settings.database_url


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    section = config.get_section(config.config_ini_section, {})
    database_url = _database_url()
    ensure_sqlite_directory(database_url)
    section["sqlalchemy.url"] = database_url
    connectable = async_engine_from_config(
        section, prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
