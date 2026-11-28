"""Task 2 audit, N+1: SQL statements per request, counted from the db log lines, at N = 1 and N = 10.

A request whose statement count grows with the number of rows it shows is an N+1. Each case below must issue
the same statements for 1 row as for 10 (ancestor_ids used to issue one SELECT per level of the category tree).
"""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator

import httpx
import pytest
import pytest_asyncio
from dishka import AsyncContainer
from fastapi import FastAPI
from testcontainers.postgres import PostgresContainer

from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.integration.fake_payment_provider import FakePaymentProvider
from tests.integration.pg import create_schema, postgres, postgres_config
from tests.integration.test_api import WEBHOOK_SECRET, _client, _open_shop, _sign_in

type Request = Callable[[], Awaitable[httpx.Response]]


pytestmark = pytest.mark.own_db


@pytest.fixture(scope="module")
def database() -> Iterator[PostgresContainer]:
    with postgres() as container:
        yield container


@pytest_asyncio.fixture(scope="module", loop_scope="session")
async def container(database: PostgresContainer) -> AsyncIterator[AsyncContainer]:
    container = setup_ioc_container(config=postgres_config(database))
    create_schema(database)
    yield container
    await container.close()


@pytest.fixture(scope="module")
def app(container: AsyncContainer) -> FastAPI:
    return create_app(container=container)


async def _statements(caplog: pytest.LogCaptureFixture, request: Request) -> list[str]:
    """The SQL statements one request issued (verb and tables, from the `db ...` lines), COMMIT/ROLLBACK aside."""
    caplog.set_level(logging.DEBUG, logger="marketplace.db")
    caplog.clear()
    response = await request()
    assert response.status_code < 400, response.text
    lines = [record.getMessage() for record in caplog.records if record.name == "marketplace.db"]
    return [line.split(" -> ")[0] for line in lines if " -> rows=" in line]


@pytest.mark.asyncio(loop_scope="session")
async def test_order_reads_issue_the_same_statements_for_1_and_10_orders(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    seen: dict[int, dict[str, list[str]]] = {}
    for count in (1, 10):
        async with _client(app) as seller, _client(app) as buyer, _client(app) as provider_client:
            shop = await _open_shop(seller, [("1.00", 0, 1000)])
            await _sign_in(buyer, f"orders{count}")
            provider = FakePaymentProvider(provider_client, WEBHOOK_SECRET)
            for _ in range(count):
                item = {"product_id": shop.product_ids[0], "quantity": 1}
                order = await buyer.post("/orders/checkout", json={"items": [item]})
                assert order.status_code == 201, order.text
                assert (await provider.payment_succeeded(order.json()["id"], amount="1.00")).status_code == 204
            seen[count] = {
                path: await _statements(caplog, lambda: client.get(path))
                for client, path in (
                    (buyer, "/orders/me"),
                    (seller, "/orders/stats/statuses"),
                    (seller, "/orders/stats/daily-revenue"),
                )
            }
            assert len((await buyer.get("/orders/me")).json()) == count
    assert seen[1] == seen[10], seen
    assert seen[10]["/orders/me"][-1] == "db SELECT orders,order_items"  # one statement for the whole list


@pytest.mark.asyncio(loop_scope="session")
async def test_catalog_and_checkout_issue_the_same_statements_for_1_and_10_rows(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    seen: dict[int, dict[str, list[str]]] = {}
    for count in (1, 10):
        async with _client(app) as seller, _client(app) as buyer:
            shop = await _open_shop(seller, [("2.00", 0, 100)] * count)
            category = (await seller.get(f"/products/{shop.product_ids[0]}")).json()["category_id"]
            await _sign_in(buyer, f"cart{count}")
            items = [{"product_id": product_id, "quantity": 1} for product_id in shop.product_ids]
            seen[count] = {
                "GET /products/": await _statements(
                    caplog, lambda: buyer.get("/products/", params={"category_id": category})
                ),
                "POST /orders/checkout": await _statements(
                    caplog, lambda: buyer.post("/orders/checkout", json={"items": items})
                ),
            }
            order_id = (await buyer.get("/orders/me")).json()[0]["id"]
            seen[count]["POST /orders/{id}/cancel"] = await _statements(
                caplog, lambda: buyer.post(f"/orders/{order_id}/cancel")
            )
    assert seen[1] == seen[10], seen


@pytest.mark.asyncio(loop_scope="session")
async def test_moving_a_category_reads_its_ancestors_in_one_statement(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    seen: dict[int, list[str]] = {}
    async with _client(app) as user:
        await _sign_in(user, "tree")
        for depth in (1, 5):
            parent: int | None = None
            for level in range(depth):  # a chain root -> ... -> leaf, `depth` levels deep
                created = await user.post("/categories/", json={"name": f"L{level}", "parent_category_id": parent})
                parent = created.json()["id"]
            moved = (await user.post("/categories/", json={"name": "moved"})).json()["id"]
            seen[depth] = await _statements(
                caplog, lambda: user.patch(f"/categories/{moved}", json={"parent_category_id": parent})
            )
    assert seen[1] == seen[5], "\n".join(
        f"depth {depth}: {len(found)} statements: {found}" for depth, found in seen.items()
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_the_sliding_session_expiry_is_written_once_per_request(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    async with _client(app) as reader:
        await _sign_in(reader, "slide-once")
        read = await _statements(caplog, lambda: reader.get("/orders/me"))
        command = await _statements(caplog, lambda: reader.post("/categories/", json={"name": "once"}))
    # a command wrote it twice: in its own transaction, then again when the request's session flushed on commit
    assert (read.count("db UPDATE sessions"), command.count("db UPDATE sessions")) == (1, 1), (read, command)
