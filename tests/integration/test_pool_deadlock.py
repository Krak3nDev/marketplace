"""A signed-in request never holds one pooled connection while it waits for a second (Task 5, final-x3).

The identity check reads the session and stores its sliding expiry in a transaction of its own. If the read held
the request's connection meanwhile, a pool with one connection could never serve a signed-in request: it would
wait for itself until the pool timeout. With one connection and a 1 s timeout, these requests must still answer.
"""

from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from dishka import AsyncContainer
from fastapi import FastAPI
from testcontainers.postgres import PostgresContainer

from marketplace.infrastructure.persistence import setup
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.integration.pg import create_schema, postgres, postgres_config
from tests.integration.test_api import _client, _sign_in

pytestmark = pytest.mark.own_db


@pytest.fixture(scope="module")
def database() -> Iterator[PostgresContainer]:
    with postgres() as container:
        create_schema(container)
        yield container


@pytest_asyncio.fixture(scope="module", loop_scope="session")
async def one_connection_app(database: PostgresContainer) -> AsyncIterator[FastAPI]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(setup, "POOL_SIZE", 1)
        patch.setattr(setup, "MAX_OVERFLOW", 0)
        patch.setattr(setup, "POOL_TIMEOUT_SECONDS", 1)
        container: AsyncContainer = setup_ioc_container(config=postgres_config(database))
        app = create_app(container=container)
        async with app.router.lifespan_context(app):
            yield app


@pytest.mark.asyncio(loop_scope="session")
async def test_signed_in_requests_work_with_a_single_pooled_connection(one_connection_app: FastAPI) -> None:
    async with _client(one_connection_app) as client:
        await _sign_in(client, "one-connection")
        for _ in range(3):
            orders = await client.get("/orders/me")
            assert orders.status_code == 200, orders.text  # 503 (pool timeout) if the check nested connections
            assert orders.json() == []
        stats = await client.get("/orders/stats/statuses")  # asks for the current shop: identity first
        assert stats.status_code == 403, stats.text  # not a seller: answered, not a pool timeout
        checkout = await client.post("/orders/checkout", json={"items": [{"product_id": 999_999, "quantity": 1}]})
        assert checkout.status_code == 404, checkout.text  # identity, then the product lock on one connection
        logout = await client.post("/auth/logout")
        assert logout.status_code == 200, logout.text
        assert (await client.get("/orders/me")).status_code == 401  # the revoke reached the database
