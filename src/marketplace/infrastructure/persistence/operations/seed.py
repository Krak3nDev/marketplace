"""Seed: reference data for a fresh database (staging), separate from migrations and run once by hand.

Migrations carry the schema of every environment; seed data is only for an environment that starts empty, so it is
not a migration. Idempotent: a category that already exists is not added again, so a second run changes nothing.
"""

from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["SEED_CATEGORIES", "seed"]

SEED_CATEGORIES: Final = ("Electronics", "Books", "Home", "Clothing")

_SEED_LOCK: Final = 7_202_604  # pg_advisory_xact_lock key: two seed runs at once do not both insert
_ADD_CATEGORY: Final = text(
    "INSERT INTO categories (name) SELECT CAST(:name AS VARCHAR)"
    " WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = :name AND parent_category_id IS NULL)"
)


async def seed(engine: AsyncEngine) -> int:
    """Add the missing top-level categories; returns how many were added."""
    added = 0
    async with engine.begin() as connection:
        await connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SEED_LOCK})
        for name in SEED_CATEGORIES:
            added += (await connection.execute(_ADD_CATEGORY, {"name": name})).rowcount
    return added
