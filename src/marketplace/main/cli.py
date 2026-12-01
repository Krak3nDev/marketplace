"""`marketplace <command>`: the container's start and the separate database steps of a deploy.

    marketplace start           # the image's CMD: structural migrations, then the API (same on staging and prod)
    marketplace [serve]         # the API only (uvicorn, logging from main/logging.json), on $HOST:$PORT
    marketplace migrate         # structural migrations only: alembic upgrade head
    marketplace update-data     # data backfills in small batches (non-blocking), after the deploy
    marketplace create-indexes  # CREATE INDEX CONCURRENTLY, after the deploy; may take long
    marketplace seed            # reference data for a fresh database, once by hand

The database comes from DATABASE_URL or the POSTGRES_* variables (DbConfig.from_env).
"""

import argparse
import asyncio
import logging
import os
from collections.abc import Awaitable, Callable, Sequence

import uvicorn
from sqlalchemy.ext.asyncio import AsyncEngine

from marketplace.infrastructure.config import DbConfig
from marketplace.infrastructure.persistence.operations.data_updates import run_data_updates
from marketplace.infrastructure.persistence.operations.indexes import create_indexes
from marketplace.infrastructure.persistence.operations.schema import Ahead, schema_state, upgrade_schema
from marketplace.infrastructure.persistence.operations.seed import seed
from marketplace.infrastructure.persistence.setup import create_engine
from marketplace.main.business_process import start_business_process
from marketplace.main.log import parse_logging_config, setup_logging

__all__ = ["main"]

logger = logging.getLogger(__name__)

COMMANDS = ("start", "serve", "migrate", "update-data", "create-indexes", "seed")


def serve() -> None:
    uvicorn.run(
        "marketplace.main.web_entrypoint:main",
        factory=True,
        host=os.environ.get("HOST", "127.0.0.1"),  # the image sets HOST=0.0.0.0
        port=int(os.environ.get("PORT", "8000")),
        log_config=parse_logging_config(),
        proxy_headers=True,  # behind the platform's load balancer
        forwarded_allow_ips="*",
        timeout_graceful_shutdown=25,  # Render waits 30 s after SIGTERM before SIGKILL
    )


def migrate() -> None:
    state = _on_database(schema_state)
    if isinstance(state, Ahead):
        # a newer version has migrated (a rollback, or an old instance waking up): Alembic cannot upgrade from a
        # revision it does not know, and the schema is compatible with this version by rule (adr/0015)
        logger.warning("structural migrations: skipped, the database is at %s, newer than this version", state.current)
        return
    logger.info("structural migrations: alembic upgrade head")
    upgrade_schema()
    logger.info("structural migrations: done")


def _on_database[T](step: Callable[[AsyncEngine], Awaitable[T]]) -> T:
    async def run() -> T:
        engine = create_engine(DbConfig.from_env())
        try:
            return await step(engine)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="marketplace", description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    # no command = serve, so `uv run marketplace` starts the API locally as before (the image runs `start`)
    parser.add_argument("command", choices=COMMANDS, nargs="?", default="serve")
    command: str = parser.parse_args(argv).command
    setup_logging()
    if command != "serve":  # a deploy step is one business process: its lines (migrations, SQL) share one id
        logger.info("%s: business process %s", command, start_business_process())
    match command:
        case "start":
            migrate()
            serve()
        case "serve":
            serve()
        case "migrate":
            migrate()
        case "update-data":
            logger.info("data updates: rows changed %s", _on_database(run_data_updates))
        case "create-indexes":
            logger.info("online indexes: built %s", _on_database(create_indexes) or "none (all exist)")
        case "seed":
            logger.info("seed: %d categories added", _on_database(seed))
        case _:
            parser.error(f"unknown command {command}")
