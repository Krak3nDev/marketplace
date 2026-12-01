"""A throwaway PostgreSQL for test modules other than test_api.py (each module gets its own database)."""

from collections.abc import Iterator
from contextlib import contextmanager

from testcontainers.postgres import PostgresContainer

from marketplace.main.config import Config, DbConfig, PaymentConfig, PostgresStorage
from tests.db import alembic, ensure_docker_host, postgres_env
from tests.integration.test_api import WEBHOOK_SECRET

__all__ = ["create_schema", "postgres", "postgres_config"]


@contextmanager
def postgres() -> Iterator[PostgresContainer]:
    ensure_docker_host()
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


def create_schema(container: PostgresContainer) -> None:
    """The schema comes from the migrations, as in production (`alembic upgrade head`), never from create_all."""
    env = postgres_env(
        host=container.get_container_host_ip(), port=int(container.get_exposed_port(5432)), database="marketplace"
    )
    alembic("upgrade", "head", env=env)
