"""Data updates (backfills), a separate non-blocking step: in small batches, each batch its own short transaction.

A structural migration changes the schema and must stay fast: it runs on start, under a lock timeout. Rewriting
many rows inside it would hold row locks and the start for as long as the update takes. A data update runs after
the new version is serving instead, batch by batch, so readers and writers wait at most one batch.

How to add one (expand -> backfill -> contract):
1. a structural migration adds the new column, nullable or with a default (the old code keeps working);
2. a `DataUpdate` here fills it: `batch_sql` updates at most `:batch` rows that still need it and is idempotent;
3. once `marketplace update-data` has run everywhere, a later migration adds the NOT NULL / CHECK.

Nothing needs a backfill now, so the list is empty. The data fixes in migrations written before this rule
(b4e8a1c9d2f3, 5b1e0c7d2a91, 9c3d2f1a7b64) stay as they are: they have already run, and history is not rewritten.
"""

from dataclasses import dataclass
from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["DATA_UPDATES", "DataUpdate", "run_data_updates"]


@dataclass(frozen=True, slots=True)
class DataUpdate:
    name: str
    batch_sql: str


DATA_UPDATES: Final[tuple[DataUpdate, ...]] = ()


async def run_data_updates(
    engine: AsyncEngine, updates: tuple[DataUpdate, ...] = DATA_UPDATES, *, batch: int = 1000
) -> dict[str, int]:
    """Run every update until a batch touches no row; returns the rows changed per update."""
    changed: dict[str, int] = {}
    for update in updates:
        changed[update.name] = 0
        while True:
            async with engine.begin() as connection:
                rows = (await connection.execute(text(update.batch_sql), {"batch": batch})).rowcount
            if rows == 0:
                break
            changed[update.name] += rows
    return changed
