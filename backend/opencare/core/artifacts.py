# SPDX-License-Identifier: AGPL-3.0-or-later
"""Archivio su filesystem degli artefatti PDF firmati.

Il percorso è relativo a ``settings.artifact_dir``; il nome è lo SHA-256 del
contenuto, quindi un artefatto non può essere sovrascritto con byte diversi
senza cambiare nome. La verifica rilegge il file e confronta l'hash.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


class ArtifactStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def save(
        self, *, folder: str, name: str, data: bytes, extension: str = "pdf"
    ) -> tuple[str, str]:
        digest = hashlib.sha256(data).hexdigest()
        directory = self.root / folder
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f"{name}-{digest[:16]}.{extension}"
        if not target.exists():
            target.write_bytes(data)
        return f"{folder}/{target.name}", digest

    def read(self, relative_path: str) -> bytes:
        return (self.root / relative_path).read_bytes()

    def digest(self, relative_path: str) -> str:
        return hashlib.sha256(self.read(relative_path)).hexdigest()


__all__ = ["ArtifactStore"]
