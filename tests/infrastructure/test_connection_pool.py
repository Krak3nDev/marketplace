"""The connection pool stays under PostgreSQL's default max_connections (100) with room for a second instance."""

from typing import Final

import pytest
from sqlalchemy.pool import QueuePool

from marketplace.infrastructure.config import DbConfig
from marketplace.infrastructure.persistence.setup import MAX_OVERFLOW, POOL_SIZE, POOL_TIMEOUT_SECONDS, create_engine

POSTGRES_DEFAULT_MAX_CONNECTIONS: Final = 100


@pytest.mark.asyncio
async def test_the_engine_uses_the_bounded_pool() -> None:
    engine = create_engine(DbConfig(host="127.0.0.1", port=1, user="u", password="p", database="d"))  # no connect
    try:
        pool = engine.sync_engine.pool
        assert isinstance(pool, QueuePool)
        assert (pool.size(), pool.timeout()) == (POOL_SIZE, POOL_TIMEOUT_SECONDS)
        assert pool._max_overflow == MAX_OVERFLOW  # no public accessor
    finally:
        await engine.dispose()


def test_two_instances_fit_into_the_server_with_room_to_spare() -> None:
    """Blue-green runs the old and the new instance at once; migrations and psql need connections too."""
    assert 2 * (POOL_SIZE + MAX_OVERFLOW) <= POSTGRES_DEFAULT_MAX_CONNECTIONS // 2
