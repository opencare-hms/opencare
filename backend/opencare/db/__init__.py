# SPDX-License-Identifier: AGPL-3.0-or-later
"""Database package."""

from opencare.db.base import Base
from opencare.db.session import Database

__all__ = ["Base", "Database"]
