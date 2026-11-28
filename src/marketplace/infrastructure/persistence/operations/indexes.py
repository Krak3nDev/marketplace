"""Indexes built online, as a separate step: `CREATE INDEX CONCURRENTLY`, never inside a start-up migration.

On a big table an index build takes long (up to an hour). Inside the migrations the container runs on start it would
hold the start past the platform's deadline: the deploy is killed, the container restarts and builds again — the
"timeout -> crash -> restart" loop. CONCURRENTLY does not block writes, but it cannot run in a transaction, so every
statement here runs in autocommit. A build that was interrupted leaves an INVALID index; the next run drops and
rebuilds it. These indexes are not in the table metadata, so `alembic check` / autogenerate skip them (env.py).
"""

from dataclasses import dataclass
from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["ONLINE_INDEXES", "OnlineIndex", "create_indexes"]


@dataclass(frozen=True, slots=True)
class OnlineIndex:
    name: str
    table: str
    columns: tuple[str, ...]
    why: str


ONLINE_INDEXES: Final = (
    OnlineIndex(
        name="ix_products_category_id",
        table="products",
        columns=("category_id",),
        why="GET /products/?category_id filters by it; deleting a category checks products (FK ON DELETE RESTRICT)",
    ),
    OnlineIndex(
        name="ix_orders_user_id",
        table="orders",
        columns=("user_id",),
        why="GET /orders/me filters by it: without it every call reads every order (Task 5, adr/0020)",
    ),
    OnlineIndex(
        name="ix_categories_parent_category_id",
        table="categories",
        columns=("parent_category_id",),
        why="deleting a category sets its children's parent to NULL (FK ON DELETE SET NULL)",
    ),
)

_STATE: Final = text(
    "SELECT i.indisvalid FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid"
    " WHERE c.relname = :name AND c.relnamespace = current_schema()::regnamespace"
)


async def create_indexes(engine: AsyncEngine, indexes: tuple[OnlineIndex, ...] = ONLINE_INDEXES) -> list[str]:
    """Build the missing indexes; returns the names built. Running it again does nothing."""
    built: list[str] = []
    autocommit = engine.execution_options(isolation_level="AUTOCOMMIT")
    async with autocommit.connect() as connection:
        await connection.execute(text("SET statement_timeout = 0"))  # a long build is expected here
        for index in indexes:
            valid = (await connection.execute(_STATE, {"name": index.name})).scalar_one_or_none()
            if valid is True:
                continue
            if valid is False:  # left by an interrupted build
                await connection.execute(text(f'DROP INDEX CONCURRENTLY IF EXISTS "{index.name}"'))
            columns = ", ".join(f'"{column}"' for column in index.columns)
            await connection.execute(text(f'CREATE INDEX CONCURRENTLY "{index.name}" ON "{index.table}" ({columns})'))
            built.append(index.name)
    return built
