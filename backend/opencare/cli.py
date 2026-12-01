# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comandi amministrativi OpenCare.

    python -m opencare.cli gen-key
    python -m opencare.cli init-db
    python -m opencare.cli seed --admin-username admin
    python -m opencare.cli verify-audit
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import secrets
import sys
from pathlib import Path

from pydantic import ValidationError

from opencare.core.config import Settings, get_settings
from opencare.core.crypto import Encryptor, KeyRing, configure_crypto
from opencare.db.session import Database

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="opencare", description="OpenCare — comandi amministrativi"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("gen-key", help="genera una chiave maestra base64 da 32 byte")

    init_db = sub.add_parser("init-db", help="applica le migrazioni Alembic")
    init_db.add_argument("--revision", default="head")

    seed = sub.add_parser("seed", help="crea/aggiorna organizzazione, ruoli, permessi e admin")
    seed.add_argument("--admin-username", default="admin")
    seed.add_argument("--admin-password", default=None)
    seed.add_argument("--admin-full-name", default="Amministratore OpenCare")
    seed.add_argument("--admin-professional-role", default="AMMINISTRATIVO")

    sub.add_parser("verify-audit", help="verifica la catena di hash dell'audit log")

    restore = sub.add_parser(
        "restore-backup",
        help="ripristina un backup cifrato (a servizio fermo)",
    )
    restore.add_argument("--id", required=True, help="identificativo del backup")
    return parser


def _alembic_config(settings: Settings):
    from alembic.config import Config

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.attributes["settings"] = settings
    config.attributes["sqlalchemy_url"] = settings.database_url
    return config


async def _seed(settings: Settings, args: argparse.Namespace) -> int:
    from opencare.services.seed import seed_core

    database = Database(settings)
    try:
        async with database.session() as session:
            result = await seed_core(
                session,
                settings,
                admin_username=args.admin_username,
                admin_password=args.admin_password,
                admin_full_name=args.admin_full_name,
                admin_professional_role=args.admin_professional_role,
            )
    finally:
        await database.dispose()

    print(
        f"Struttura di setup: {result.organization.name} "
        f"({result.organization.code} · {result.organization.id})"
    )
    print(f"Reparti: {len(result.departments)}")
    print(f"Permessi creati: {result.permissions_created}")
    print(f"Ruoli creati: {result.roles_created}")
    print(f"Utente amministratore: {result.admin.username} ({result.admin.id})")
    if result.admin_password:
        print("")
        print("Password temporanea (mostrata una sola volta):")
        print(f"  {result.admin_password}")
        print("Al primo accesso sarà richiesto il cambio password.")
    return 0


async def _verify_audit(settings: Settings) -> int:
    from opencare.services.audit import AuditService

    database = Database(settings)
    try:
        async with database.session() as session:
            verification = await AuditService(session).verify_chain()
    finally:
        await database.dispose()

    if verification.ok:
        print(f"Catena di audit integra: {verification.checked} eventi verificati.")
        return 0
    print(
        "CATENA DI AUDIT NON VALIDA: "
        f"rotto in {verification.first_break_id or '-'} ({verification.reason}) "
        f"dopo {verification.checked} eventi."
    )
    return 1


def _restore_backup(settings: Settings, backup_id: str) -> int:
    """Ripristina un backup ``.ocbackup`` sul file SQLite, a servizio fermo."""
    import hashlib
    import json
    import shutil

    from opencare.core.crypto import get_encryptor

    folder = Path(settings.artifact_dir) / "backups"
    path = folder / f"{backup_id}.ocbackup"
    if not path.exists():
        print(f"Backup non trovato: {backup_id}", file=sys.stderr)
        return 1
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw = base64.b64decode(
        get_encryptor().decrypt(payload["payload"], aad=f"backup:{backup_id}")
    )
    if hashlib.sha256(raw).hexdigest() != payload["sha256"]:
        print("Hash del backup non corrispondente: ripristino annullato.", file=sys.stderr)
        return 1
    if "///" not in settings.database_url:
        print("Il ripristino supporta solo database SQLite.", file=sys.stderr)
        return 2
    database_path = Path(settings.database_url.split("///", 1)[1])
    if database_path.exists():
        safety = database_path.with_suffix(database_path.suffix + ".pre-restore")
        shutil.copy2(database_path, safety)
        print(f"Copia di sicurezza: {safety}")
    database_path.parent.mkdir(parents=True, exist_ok=True)
    database_path.write_bytes(raw)
    print(f"Backup {backup_id} ripristinato in {database_path}. Riavviare il servizio.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command == "gen-key":
        print(base64.b64encode(secrets.token_bytes(32)).decode("ascii"))
        return 0

    try:
        settings = get_settings()
    except ValidationError as exc:
        print("Configurazione non valida:", file=sys.stderr)
        for error in exc.errors():
            print(f"  - {error['msg']}", file=sys.stderr)
        return 2

    configure_crypto(
        Encryptor(KeyRing.from_base64(settings.master_key.get_secret_value()))
    )

    if args.command == "init-db":
        from alembic import command

        command.upgrade(_alembic_config(settings), args.revision)
        print(f"Migrazioni applicate fino a: {args.revision}")
        return 0

    if args.command == "seed":
        return asyncio.run(_seed(settings, args))

    if args.command == "verify-audit":
        return asyncio.run(_verify_audit(settings))

    if args.command == "restore-backup":
        return _restore_backup(settings, args.id)

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
