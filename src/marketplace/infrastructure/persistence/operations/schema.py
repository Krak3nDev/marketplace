"""Structural migrations: run on container start, and the schema state the readiness probe reports.

The image holds only the installed package (no alembic.ini), so Alembic is configured in code from the migrations
directory inside the package. `env.py` takes the database from the environment (DbConfig.from_env).
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Final

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = [
    "MIGRATIONS",
    "Ahead",
    "AtHead",
    "Behind",
    "SchemaState",
    "Unreachable",
    "alembic_config",
    "schema_state",
    "upgrade_schema",
]

MIGRATIONS: Final = Path(__file__).resolve().parents[1] / "migrations"


@dataclass(frozen=True, slots=True)
class AtHead:
    revision: str


@dataclass(frozen=True, slots=True)
class Behind:
    """The database is older than this version: its structural migrations have not run (yet)."""

    current: tuple[str, ...]
    head: str


@dataclass(frozen=True, slots=True)
class Ahead:
    """The database has a revision this version does not know: a newer version has migrated it.

    During a blue-green deploy the old instance keeps serving until the new one is ready, so this is not a failure;
    it is why every structural migration must stay compatible with the previous version of the code.
    """

    current: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Unreachable:
    error: str


type SchemaState = AtHead | Behind | Ahead | Unreachable


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    return config


def upgrade_schema() -> None:
    """`alembic upgrade head`; must be called outside a running event loop (env.py runs its own)."""
    command.upgrade(alembic_config(), "head")


@cache
def _known() -> tuple[str, frozenset[str]]:
    """This version's head and every revision it knows, read from the migration files once per process."""
    script = ScriptDirectory.from_config(alembic_config())
    head = script.get_current_head()
    if head is None:
        raise RuntimeError(f"no migrations in {MIGRATIONS}")
    return head, frozenset(revision.revision for revision in script.walk_revisions())


def _current_heads(connection: Connection) -> Sequence[str]:
    return MigrationContext.configure(connection).get_current_heads()


async def schema_state(engine: AsyncEngine, *, timeout: float = 3.0) -> SchemaState:
    head, known = _known()
    try:
        async with asyncio.timeout(timeout):
            async with engine.connect() as connection:
                current = tuple(await connection.run_sync(_current_heads))
    except (OSError, SQLAlchemyError, TimeoutError) as error:
        return Unreachable(error=type(error).__name__)
    if current == (head,):
        return AtHead(revision=head)
    if set(current) <= known:
        return Behind(current=current, head=head)
    return Ahead(current=current)
