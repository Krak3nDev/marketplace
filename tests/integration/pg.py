"""A throwaway PostgreSQL for test modules other than test_api.py (each module gets its own database)."""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from dishka import AsyncContainer
from sqlalchemy.ext.asyncio import AsyncEngine
from testcontainers.postgres import PostgresContainer

from marketplace.infrastructure.persistence.tables import base as tables_base
from marketplace.main.config import Config, DbConfig, PaymentConfig, PostgresStorage
from tests.integration.test_api import WEBHOOK_SECRET, _ensure_docker_host

__all__ = ["create_schema", "postgres", "postgres_config"]


@contextmanager
def postgres() -> Iterator[PostgresContainer]:
    _ensure_docker_host()
    with PostgresContainer(
        image="postgres:16", username="test", password="test", dbname="marketplace", driver="psycopg"
    ) as container:
        yield container


def postgres_config(container: PostgresContainer) -> Config:
    """Built directly, not from os.environ (test_api's fixtures set the environment for their own database)."""
    db = DbConfig(
        host=container.get_container_host_ip(),
        port=int(container.get_exposed_port(5432)),
        user="test",
        password="test",
        database="marketplace",
    )
    return Config(storage=PostgresStorage(db=db), payment=PaymentConfig(webhook_secret=WEBHOOK_SECRET))


async def create_schema(container: AsyncContainer) -> None:
    engine = await container.get(AsyncEngine)
    for attempt in range(20):
        try:
            async with engine.begin() as connection:
                await connection.run_sync(tables_base.mapper_registry.metadata.create_all)
            return
        except Exception:
            if attempt == 19:
                raise
            await asyncio.sleep(0.5)
