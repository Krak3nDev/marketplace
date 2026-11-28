import json
import logging
import os
import re
import subprocess
import sys
import uuid
from collections.abc import Awaitable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import AsyncIterator, Final, Iterator

import httpx
import pytest
import pytest_asyncio
from asgi_correlation_id import CorrelationIdFilter
from dishka import AsyncContainer
from fastapi import FastAPI
from httpx import ASGITransport
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
from testcontainers.postgres import PostgresContainer

from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.domain.entities.order.order import DraftOrder, PaidOrder, PendingPaymentOrder
from marketplace.domain.value_objects import Money
from marketplace.infrastructure.persistence.order_repo import SQLOrderRepository
from marketplace.infrastructure.persistence.product_repo import SQLProductRepository
from marketplace.infrastructure.persistence.tables.base import mapper_registry
from marketplace.main.config import Config, load_config
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.db import REPO_ROOT, alembic, ensure_docker_host
from tests.integration.fake_payment_provider import FakePaymentProvider, notification, sign

WEBHOOK_SECRET = "test-webhook-secret"

# ---------- Containers & config ----------


ensure_docker_host()


@dataclass(frozen=True, slots=True)
class Database:
    host: str
    port: int

    def url(self, dbname: str = "marketplace") -> str:
        return f"postgresql+psycopg://test:test@{self.host}:{self.port}/{dbname}"


# host:port of an already running and migrated PostgreSQL (user/password "test", database "marketplace"); mutation
# testing runs the suite once per mutant and must not start a container each time. Unset: a fresh testcontainer.
EXTERNAL_TEST_DB: Final = os.environ.get("MARKETPLACE_TEST_DB")


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[Database]:
    if EXTERNAL_TEST_DB:
        host, port = EXTERNAL_TEST_DB.rsplit(":", 1)
        yield Database(host=host, port=int(port))
        return
    with PostgresContainer(
        image="postgres:16",
        username="test",
        password="test",
        dbname="marketplace",
        driver="psycopg",
    ) as pg:
        yield Database(host=pg.get_container_host_ip(), port=int(pg.get_exposed_port(5432)))


@pytest.fixture(scope="session")
def config(postgres_container: Database) -> Config:
    os.environ["POSTGRES_HOST"] = postgres_container.host
    os.environ["POSTGRES_PORT"] = str(postgres_container.port)
    os.environ["POSTGRES_USER"] = "test"
    os.environ["POSTGRES_PASSWORD"] = "test"
    os.environ["POSTGRES_DB"] = "marketplace"
    os.environ["PAYMENT_WEBHOOK_SECRET"] = WEBHOOK_SECRET

    return load_config()


@pytest.fixture(scope="session")
def container_factory(config: Config) -> AsyncContainer:
    return setup_ioc_container(config=config)


@pytest.fixture(scope="session", autouse=True)
def prepare_schema(config: Config) -> None:
    """The schema comes from the migrations (`alembic upgrade head`), as in a deployment, not from create_all."""
    if EXTERNAL_TEST_DB:
        return  # `make mutation` migrates the shared database once, before the first mutant
    alembic("upgrade", "head", env=os.environ)


@pytest.fixture(scope="session")
def app(container_factory: AsyncContainer) -> FastAPI:
    return create_app(container=container_factory)


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def http_client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver/api") as client:
        yield client


async def register_user(client: httpx.AsyncClient, email: str) -> int:
    payload = {
        "first_name": "John",
        "last_name": "Doe",
        "email": email,
        "password": "supersecret",
        "phone": "+380501112233",
    }
    resp = await client.post("/users/", json=payload)
    assert resp.status_code == 201, resp.text
    created_id: int = resp.json()["id"]
    return created_id


async def login(client: httpx.AsyncClient, email: str, password: str) -> None:
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text


def _unique_email(prefix: str) -> str:
    return f"{prefix}-{os.urandom(4).hex()}@example.com"


@asynccontextmanager
async def _client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """A separate cookie jar per actor (buyer, seller, anonymous)."""
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api") as client:
        yield client


async def _sign_in(client: httpx.AsyncClient, prefix: str) -> int:
    email = _unique_email(prefix)
    user_id = await register_user(client, email)
    await login(client, email, "supersecret")
    return user_id


@dataclass(frozen=True, slots=True)
class Shop:
    seller_id: int
    product_ids: list[int]
    product_names: list[str]


async def _open_shop(client: httpx.AsyncClient, products: list[tuple[str, int, int]]) -> Shop:
    """Sign in a new seller and list products given as (price, discount %, stock)."""
    user_id = await _sign_in(client, "seller")
    seller = await client.post(
        "/sellers/",
        json={
            "user_id": user_id,
            "store_name": f"Store {user_id}",
            "contact_info": "-",
            "return_policy": "-",
            "delivery_terms": "-",
        },
    )
    assert seller.status_code == 201, seller.text
    category = await client.post("/categories/", json={"name": f"Cat {user_id}"})
    assert category.status_code == 201, category.text
    product_ids: list[int] = []
    product_names = [f"Product {index} of {user_id}" for index in range(len(products))]
    for name, (price, discount, stock) in zip(product_names, products):
        created = await client.post(
            "/products/",
            json={
                "name": name,
                "description": None,
                "price": price,
                "discount": discount,
                "stock_quantity": stock,
                "category_id": category.json()["id"],
            },
        )
        assert created.status_code == 201, created.text
        product_ids.append(created.json()["id"])
    return Shop(seller_id=seller.json()["id"], product_ids=product_ids, product_names=product_names)


@pytest.mark.asyncio(loop_scope="session")
async def test_seller_lists_products_in_the_catalog(app: FastAPI) -> None:
    async with _client(app) as seller:
        shop = await _open_shop(seller, [("10.00", 0, 5)])
        resp = await seller.get(f"/products/{shop.product_ids[0]}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["owner_id"] == shop.seller_id


@pytest.mark.asyncio(loop_scope="session")
async def test_register_user(http_client: httpx.AsyncClient) -> None:
    email = _unique_email("register")
    user_id = await register_user(http_client, email)
    assert isinstance(user_id, int)


@pytest.mark.asyncio(loop_scope="session")
async def test_login_sets_session_cookie(
    http_client: httpx.AsyncClient,
) -> None:
    email = _unique_email("login")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    assert "session_id" in http_client.cookies


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def shop(app: FastAPI) -> AsyncIterator[Shop]:
    """A seller with plenty of stock, for tests that only need something to buy."""
    async with _client(app) as seller:
        yield await _open_shop(seller, [("9.99", 0, 10_000), ("100.50", 0, 10_000), ("0.10", 0, 10_000)])


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def provider(app: FastAPI) -> AsyncIterator[FakePaymentProvider]:
    async with _client(app) as client:  # no session cookie: the provider is not a user
        yield FakePaymentProvider(client, WEBHOOK_SECRET)


async def _checkout(client: httpx.AsyncClient, shop: Shop) -> int:
    return await _checkout_items(client, [(shop.product_ids[0], 2)])


@pytest.mark.asyncio(loop_scope="session")
async def test_checkout_creates_order(http_client: httpx.AsyncClient, shop: Shop) -> None:
    email = _unique_email("checkout")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    order_id = await _checkout(http_client, shop)
    assert isinstance(order_id, int)


@pytest.mark.asyncio(loop_scope="session")
async def test_orders_me_returns_orders(http_client: httpx.AsyncClient, shop: Shop) -> None:
    email = _unique_email("ordersme")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    order_id = await _checkout(http_client, shop)

    resp = await http_client.get("/orders/me")
    assert resp.status_code == 200, resp.text
    [order] = [o for o in resp.json() if o["id"] == order_id]
    assert order["status"] == "PENDING_PAYMENT"
    assert abs(datetime.fromisoformat(order["created_at"]) - datetime.now(UTC)) < timedelta(minutes=5)


NO_ORDERS = {"DRAFT": 0, "PENDING_PAYMENT": 0, "PAID": 0, "FULFILLED": 0, "CANCELLED": 0}


@pytest.mark.asyncio(loop_scope="session")
async def test_stats_show_only_the_current_sellers_orders(
    app: FastAPI, shop: Shop, provider: FakePaymentProvider
) -> None:
    async with _client(app) as seller, _client(app) as buyer, _client(app) as anonymous:
        (product,) = (await _open_shop(seller, [("4.00", 0, 10)])).product_ids
        await _sign_in(buyer, "stats")
        paid = await _checkout_items(buyer, [(product, 2)])
        await _checkout_items(buyer, [(product, 1)])
        assert (await provider.payment_succeeded(paid, amount="8.00")).status_code == 204
        # another shop's sale, same day, must not leak into this seller's numbers
        other = await _checkout(buyer, shop)
        assert (await provider.payment_succeeded(other, amount="19.98")).status_code == 204

        statuses = await seller.get("/orders/stats/statuses")
        assert statuses.status_code == 200, statuses.text
        assert statuses.json() == {**NO_ORDERS, "PAID": 1, "PENDING_PAYMENT": 1}
        revenue = await seller.get("/orders/stats/daily-revenue")
        assert revenue.status_code == 200, revenue.text
        assert [(day["revenue"], day["orders"]) for day in revenue.json()] == [(8.0, 1)]

        # a buyer is not a seller: 403 APP_NOT_A_SELLER; without a session: 401
        for path in ("/orders/stats/statuses", "/orders/stats/daily-revenue"):
            denied = await buyer.get(path)
            assert _problem(denied) == (403, "APP_NOT_A_SELLER", "Only sellers see shop statistics")
            assert (await anonymous.get(path)).status_code == 401


VALID_USER = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "valid-input@example.com",
    "password": "supersecret",
    "phone": "+380501112233",
}


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "not-an-email"),
        ("email", "a" * 310 + "@example.com"),
        ("first_name", "   "),
        ("last_name", "x" * 31),
        ("password", "short"),
        ("password", "p" * 129),
        ("phone", "123"),
        ("phone", "+38050abc2233"),
    ],
)
async def test_register_rejects_invalid_value(http_client: httpx.AsyncClient, field: str, value: str) -> None:
    resp = await http_client.post("/users/", json={**VALID_USER, field: value})
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio(loop_scope="session")
async def test_register_normalizes_email_domain_and_trims_names(http_client: httpx.AsyncClient) -> None:
    local = f"Mixed.Case.{os.urandom(4).hex()}"  # unique: the suite also runs repeatedly on one database
    payload = {**VALID_USER, "email": f"{local}@EXAMPLE.COM", "first_name": "  Ann  "}
    assert (await http_client.post("/users/", json=payload)).status_code == 201
    login = await http_client.post(
        "/auth/login", json={"email": f"{local}@example.com", "password": VALID_USER["password"]}
    )
    assert login.status_code < 300, login.text


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize("quantity", [0, -1])
async def test_checkout_rejects_non_positive_quantity(app: FastAPI, shop: Shop, quantity: int) -> None:
    async with _client(app) as buyer:
        await _sign_in(buyer, "bounds")
        item = {"product_id": shop.product_ids[0], "quantity": quantity}
        resp = await buyer.post("/orders/checkout", json={"items": [item]})
    assert resp.status_code == 422, resp.text


# ---------- Checkout reads price, title and stock from the catalog ----------


async def _execute(container: AsyncContainer, sql: str, **params: object) -> None:
    async with container() as scope:
        engine = await scope.get(AsyncEngine)
    async with engine.begin() as conn:
        await conn.execute(text(sql), params)


async def _stock(container: AsyncContainer, product_id: int) -> object:
    return await _oracle(
        container, "SELECT stock_quantity FROM products WHERE product_id = :product_id", product_id=product_id
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_checkout_ignores_client_price_and_title(app: FastAPI, container_factory: AsyncContainer) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        shop = await _open_shop(seller, [("50.00", 20, 10)])
        await _sign_in(buyer, "tamper")
        tampered = {"product_id": shop.product_ids[0], "quantity": 2, "price_at_purchase": "0.01", "title": "free"}
        resp = await buyer.post("/orders/checkout", json={"items": [tampered]})
        assert resp.status_code == 201, resp.text
        order_id = resp.json()["id"]
        my_orders = (await buyer.get("/orders/me")).json()

    line = await _oracle(
        container_factory,
        "SELECT json_build_object('price', price_at_purchase, 'title', title, 'seller', seller_id)"
        " FROM order_items WHERE order_id = :order_id",
        order_id=order_id,
    )
    # 50.00 with a 20 % discount
    assert line == {"price": 40.0, "title": shop.product_names[0], "seller": shop.seller_id}
    assert [o["total_amount"] for o in my_orders if o["id"] == order_id] == [80.0]


@pytest.mark.asyncio(loop_scope="session")
async def test_checkout_rejects_missing_inactive_and_unpriced_products(
    app: FastAPI, container_factory: AsyncContainer
) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        on_sale, withdrawn, free = (
            await _open_shop(seller, [("5.00", 0, 10), ("5.00", 0, 10), ("5.00", 100, 10)])
        ).product_ids
        assert (await seller.delete(f"/products/{withdrawn}")).status_code == 204  # deactivates it
        await _sign_in(buyer, "unavailable")

        missing = await buyer.post("/orders/checkout", json={"items": [{"product_id": 2_000_000_000, "quantity": 1}]})
        assert _problem(missing) == (404, "DOMAIN_ENTITY_NOT_FOUND", "product_id with ID 2000000000 not found")
        for product_id in (withdrawn, free):
            resp = await buyer.post("/orders/checkout", json={"items": [{"product_id": product_id, "quantity": 1}]})
            assert _problem(resp) == (409, "DOMAIN_RULE_VIOLATED", f"Product {product_id} is not available")
        empty = await buyer.post("/orders/checkout", json={"items": []})
        assert _problem(empty) == (409, "DOMAIN_RULE_VIOLATED", "Order must contain at least one item")
        assert (await buyer.get("/orders/me")).json() == []
    assert await _stock(container_factory, on_sale) == 10


@pytest.mark.asyncio(loop_scope="session")
async def test_checkout_reserves_stock_and_rejects_more_than_left(
    app: FastAPI, container_factory: AsyncContainer
) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        (product,) = (await _open_shop(seller, [("2.00", 0, 3)])).product_ids
        await _sign_in(buyer, "stock")
        # the same product twice counts in total: 2 + 2 > 3
        twice = await buyer.post(
            "/orders/checkout",
            json={"items": [{"product_id": product, "quantity": 2}, {"product_id": product, "quantity": 2}]},
        )
        assert _problem(twice)[:2] == (409, "DOMAIN_RULE_VIOLATED"), twice.text
        assert _problem(twice)[2].startswith("Only 3 of ") and _problem(twice)[2].endswith(" left in stock.")
        assert await _stock(container_factory, product) == 3

        order_id = await _checkout_items(buyer, [(product, 3)])
        assert await _stock(container_factory, product) == 0
        sold_out = await buyer.post("/orders/checkout", json={"items": [{"product_id": product, "quantity": 1}]})
        assert sold_out.status_code == 409, sold_out.text

        assert (await buyer.post(f"/orders/{order_id}/cancel")).status_code == 204
        assert await _stock(container_factory, product) == 3
        # cancelling twice must not give the stock back twice
        assert (await buyer.post(f"/orders/{order_id}/cancel")).status_code == 409
    assert await _stock(container_factory, product) == 3


@pytest.mark.asyncio(loop_scope="session")
async def test_checkout_rejects_products_of_two_sellers(app: FastAPI) -> None:
    async with _client(app) as first, _client(app) as second, _client(app) as buyer:
        (mine,) = (await _open_shop(first, [("1.00", 0, 5)])).product_ids
        (theirs,) = (await _open_shop(second, [("1.00", 0, 5)])).product_ids
        await _sign_in(buyer, "mixed")
        resp = await buyer.post(
            "/orders/checkout",
            json={"items": [{"product_id": mine, "quantity": 1}, {"product_id": theirs, "quantity": 1}]},
        )
    assert _problem(resp) == (
        409,
        "DOMAIN_RULE_VIOLATED",
        "An order holds products of one seller; check out each seller separately",
    )


# ---------- Read-model parity: endpoints vs. the original raw SQL (oracle) ----------
# The SQL below is the pre-CQRS implementation, copied verbatim from
# infrastructure/queries/order_queries.py. The query rewrite must return the same data.

LEGACY_USER_ORDERS_SQL = """
    WITH order_totals AS (
        SELECT
            o.order_id,
            o.status,
            o.created_at,
            o.updated_at,
            COALESCE(
                SUM(oi.price_at_purchase * oi.quantity),
                0
            ) AS total_amount,
            COALESCE(SUM(oi.quantity), 0) AS items_count
        FROM orders o
        LEFT JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.user_id = :user_id
        GROUP BY o.order_id, o.status, o.created_at, o.updated_at
    )
    SELECT COALESCE(
        json_agg(
            json_build_object(
                'id', ot.order_id,
                'status', ot.status,
                'created_at', ot.created_at,
                'updated_at', ot.updated_at,
                'total_amount', ot.total_amount,
                'items_count', ot.items_count
            )
            ORDER BY ot.created_at DESC
        ),
        '[]'::json
    ) AS orders_json
    FROM order_totals ot
"""

LEGACY_STATUS_STATS_SQL = """
    SELECT COALESCE(json_object_agg(status, cnt), '{}'::json) AS stats
    FROM (
        SELECT status, COUNT(*) AS cnt
        FROM orders
        GROUP BY status
    ) s
"""

LEGACY_DAILY_REVENUE_SQL = """
    WITH daily AS (
        SELECT
            DATE_TRUNC('day', o.paid_at) AS day,
            SUM(oi.price_at_purchase * oi.quantity) AS revenue,
            COUNT(DISTINCT o.order_id) AS orders
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.paid_at IS NOT NULL
          AND o.paid_at >= :since
        GROUP BY DATE_TRUNC('day', o.paid_at)
    )
    SELECT COALESCE(
        json_agg(
            json_build_object(
                'day', to_char(day, 'YYYY-MM-DD'),
                'revenue', revenue,
                'orders', orders
            )
            ORDER BY day DESC
        ),
        '[]'::json
    ) AS revenue_json
    FROM daily
"""


def _scoped_to_seller(sql: str, *, after: str, predicate: str) -> str:
    """The legacy SQL plus only the seller filter (the fix); the rest still checks the rewrite."""
    assert sql.count(after) == 1, after
    return sql.replace(after, after + predicate)


SELLER_STATUS_STATS_SQL = _scoped_to_seller(
    LEGACY_STATUS_STATS_SQL,
    after="FROM orders\n",
    predicate="        WHERE order_id IN (SELECT order_id FROM order_items WHERE seller_id = :seller_id)\n",
)
SELLER_DAILY_REVENUE_SQL = _scoped_to_seller(
    LEGACY_DAILY_REVENUE_SQL,
    after="AND o.paid_at >= :since\n",
    predicate="          AND oi.seller_id = :seller_id\n",
)


async def _oracle(container: AsyncContainer, sql: str, **params: object) -> object:
    async with container() as scope:
        engine = await scope.get(AsyncEngine)
    async with engine.connect() as conn:
        value = (await conn.execute(text(sql), params)).scalar_one()
    return json.loads(json.dumps(value))


async def _checkout_items(client: httpx.AsyncClient, items: list[tuple[int, int]]) -> int:
    """Check out (product_id, quantity) lines."""
    payload = {"items": [{"product_id": product_id, "quantity": quantity} for product_id, quantity in items]}
    resp = await client.post("/orders/checkout", json=payload)
    assert resp.status_code == 201, resp.text
    order_id: int = resp.json()["id"]
    return order_id


@pytest.mark.asyncio(loop_scope="session")
async def test_read_models_match_legacy_sql(
    app: FastAPI, http_client: httpx.AsyncClient, container_factory: AsyncContainer, provider: FakePaymentProvider
) -> None:
    async with _client(app) as seller, _client(app) as rival:
        await _parity(http_client, seller, rival, container_factory, provider)


async def _parity(
    http_client: httpx.AsyncClient,
    seller: httpx.AsyncClient,
    rival: httpx.AsyncClient,
    container_factory: AsyncContainer,
    provider: FakePaymentProvider,
) -> None:
    shop = await _open_shop(seller, [("9.99", 0, 100), ("100.50", 0, 100), ("0.10", 0, 100), ("5.00", 0, 100)])
    widget, gadget, pin, cap = shop.product_ids
    # a paid sale of another shop: present in the global legacy numbers, absent from this seller's
    (rival_product,) = (await _open_shop(rival, [("7.00", 0, 5)])).product_ids
    rival_sale = await _checkout_items(rival, [(rival_product, 1)])
    assert (await provider.payment_succeeded(rival_sale, amount="7.00")).status_code == 204

    email = _unique_email("parity")
    user_id = await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    paid = await _checkout_items(http_client, [(widget, 2), (gadget, 1)])
    await _checkout_items(http_client, [(pin, 3)])
    cancelled = await _checkout_items(http_client, [(cap, 1)])
    assert (await provider.payment_succeeded(paid, amount="120.48")).status_code == 204  # 2 * 9.99 + 100.50
    assert (await http_client.post(f"/orders/{cancelled}/cancel")).status_code == 204

    my_orders = (await http_client.get("/orders/me")).json()
    assert my_orders == await _oracle(container_factory, LEGACY_USER_ORDERS_SQL, user_id=user_id)
    assert len(my_orders) == 3

    stats = (await seller.get("/orders/stats/statuses")).json()
    # the rewrite reports every status (0 when absent); the legacy SQL only present ones
    expected_stats = await _oracle(container_factory, SELLER_STATUS_STATS_SQL, seller_id=shop.seller_id)
    assert {status: n for status, n in stats.items() if n} == expected_stats
    assert expected_stats == {"PAID": 1, "PENDING_PAYMENT": 1, "CANCELLED": 1}

    revenue = (await seller.get("/orders/stats/daily-revenue", params={"days": 30})).json()
    since = datetime.now(timezone.utc) - timedelta(days=30)
    assert revenue == await _oracle(container_factory, SELLER_DAILY_REVENUE_SQL, since=since, seller_id=shop.seller_id)
    assert [(day["revenue"], day["orders"]) for day in revenue] == [(120.48, 1)]
    assert revenue != await _oracle(container_factory, LEGACY_DAILY_REVENUE_SQL, since=since)


@pytest.mark.asyncio(loop_scope="session")
async def test_pay_and_fulfill_persist_payment_and_delivery(
    app: FastAPI, container_factory: AsyncContainer, provider: FakePaymentProvider
) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        (product,) = (await _open_shop(seller, [("9.99", 0, 5)])).product_ids
        await _sign_in(buyer, "persist")
        order_id = await _checkout_items(buyer, [(product, 1)])
        tx = f"tx-persist-{order_id}"
        assert (await provider.payment_succeeded(order_id, amount="9.99", transaction_id=tx)).status_code == 204
        fulfil = await seller.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "TRK-1"})
        assert fulfil.status_code == 204, fulfil.text
    row = await _oracle(
        container_factory,
        "SELECT json_build_object('status', status, 'tx', transaction_id, 'paid', paid_at IS NOT NULL,"
        " 'shipped', shipped_at IS NOT NULL, 'tracking', tracking_number) FROM orders WHERE order_id = :order_id",
        order_id=order_id,
    )
    assert row == {"status": "FULFILLED", "tx": tx, "paid": True, "shipped": True, "tracking": "TRK-1"}


# ---------- audit bugs (each test failed before its fix) ----------


@pytest_asyncio.fixture(loop_scope="session")
async def anon_client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    # fresh cookie jar; unhandled errors come back as HTTP 500 instead of being re-raised
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver/api") as client:
        yield client


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize(("method", "url"), [("GET", "/orders/me"), ("POST", "/auth/logout")])
async def test_no_session_is_401_problem(anon_client: httpx.AsyncClient, method: str, url: str) -> None:
    resp = await anon_client.request(method, url)
    assert resp.status_code == 401, resp.text
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["code"] == "APP_AUTH_REQUIRED"


def test_alembic_upgrade_head_on_empty_database(postgres_container: Database, config: Config) -> None:
    name = f"migrations_{os.urandom(4).hex()}"
    admin = create_engine(postgres_container.url(), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    # upgrade an empty database, then `alembic check`: the tables in code must match the migrations
    # (the migrations build the schema the other tests use; `check` catches tables changed in code only)
    for command in (["upgrade", "head"], ["check"]):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", *command],
            env={**os.environ, "POSTGRES_DB": name},
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"alembic {' '.join(command)}:\n{result.stdout[-2000:]}{result.stderr[-3000:]}"


@pytest.mark.asyncio(loop_scope="session")
async def test_login_failures_are_one_401_and_email_taken_is_409(
    anon_client: httpx.AsyncClient, http_client: httpx.AsyncClient
) -> None:
    email = _unique_email("creds")
    await register_user(http_client, email)
    wrong_password = await anon_client.post("/auth/login", json={"email": email, "password": "wrong-password"})
    unknown_email = await anon_client.post(
        "/auth/login", json={"email": _unique_email("ghost"), "password": "supersecret"}
    )
    for resp in (wrong_password, unknown_email):  # unknown email used to be a 500
        assert resp.status_code == 401, resp.text
        assert resp.json()["code"] == "APP_INVALID_CREDENTIALS"
    taken = await anon_client.post("/users/", json={**VALID_USER, "email": email})
    assert taken.status_code == 409, taken.text
    assert taken.json()["code"] == "DOMAIN_EMAIL_TAKEN"


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize("days", [0, -5, 366])
async def test_daily_revenue_rejects_days_out_of_range(http_client: httpx.AsyncClient, days: int) -> None:
    email = _unique_email("days")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    resp = await http_client.get("/orders/stats/daily-revenue", params={"days": days})
    assert resp.status_code == 422, resp.text
    assert resp.json()["code"] == "APP_REPORT_DAYS_INVALID"


# ---------- Only the payment provider can mark an order paid ----------


async def _payment(container: AsyncContainer, order_id: int) -> object:
    return await _oracle(
        container,
        "SELECT json_build_object('status', status, 'tx', transaction_id) FROM orders WHERE order_id = :order_id",
        order_id=order_id,
    )


UNPAID = {"status": "PENDING_PAYMENT", "tx": None}


@pytest.mark.asyncio(loop_scope="session")
async def test_client_cannot_mark_order_paid(app: FastAPI, container_factory: AsyncContainer, shop: Shop) -> None:
    async with _client(app) as buyer:
        await _sign_in(buyer, "selfpay")
        order_id = await _checkout(buyer, shop)
        resp = await buyer.post(f"/orders/{order_id}/pay", json={"transaction_id": "tx-made-up"})
        assert resp.status_code in (404, 405), resp.text
        # nor can the buyer play the provider without its secret
        body = notification(order_id=order_id, amount="19.98")
        forged = await buyer.post("/payments/webhook", content=body, headers={"X-Payment-Signature": "0" * 64})
        assert forged.status_code == 401, forged.text
    assert await _payment(container_factory, order_id) == UNPAID


@pytest.mark.asyncio(loop_scope="session")
async def test_webhook_rejects_bad_signature(
    app: FastAPI, container_factory: AsyncContainer, shop: Shop, provider: FakePaymentProvider
) -> None:
    async with _client(app) as buyer:
        await _sign_in(buyer, "badsig")
        order_id = await _checkout(buyer, shop)
    body = notification(order_id=order_id, amount="19.98")
    tampered = notification(order_id=order_id, amount="0.01")
    attempts: list[tuple[bytes, str | bytes | None]] = [
        (body, None),
        (body, ""),
        (body, "é".encode("latin-1")),  # non-ASCII header value
        (body, sign("not-the-secret", body)),
        (tampered, provider.sign(body)),
    ]
    for sent, signature in attempts:
        resp = await provider.send(sent, signature)
        assert resp.status_code == 401, resp.text
    assert await _payment(container_factory, order_id) == UNPAID


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize("amount", ["19.97", "19.99", "0.01", "1998"])
async def test_webhook_rejects_wrong_amount(
    app: FastAPI, container_factory: AsyncContainer, shop: Shop, provider: FakePaymentProvider, amount: str
) -> None:
    async with _client(app) as buyer:
        await _sign_in(buyer, "amount")
        order_id = await _checkout(buyer, shop)  # 2 * 9.99 = 19.98
    resp = await provider.payment_succeeded(order_id, amount=amount)
    assert (resp.status_code, resp.json()["code"]) == (409, "DOMAIN_PAYMENT_AMOUNT_MISMATCH"), resp.text
    assert await _payment(container_factory, order_id) == UNPAID


@pytest.mark.asyncio(loop_scope="session")
async def test_webhook_is_idempotent_per_transaction(
    app: FastAPI, container_factory: AsyncContainer, shop: Shop, provider: FakePaymentProvider
) -> None:
    async with _client(app) as buyer:
        await _sign_in(buyer, "idem")
        order_id = await _checkout(buyer, shop)
        other_order = await _checkout(buyer, shop)
    tx = f"tx-idem-{order_id}"
    paid = {"status": "PAID", "tx": tx}

    for _ in range(2):  # providers retry; the repeat is acknowledged and changes nothing
        resp = await provider.payment_succeeded(order_id, amount="19.98", transaction_id=tx)
        assert resp.status_code == 204, resp.text
        assert await _payment(container_factory, order_id) == paid

    # one transaction cannot pay a second order, nor a second transaction the same order
    reused = await provider.payment_succeeded(other_order, amount="19.98", transaction_id=tx)
    assert (reused.status_code, reused.json()["code"]) == (409, "DOMAIN_TRANSACTION_REUSED"), reused.text
    assert await _payment(container_factory, other_order) == UNPAID
    again = await provider.payment_succeeded(order_id, amount="19.98", transaction_id=f"{tx}-second")
    assert (again.status_code, again.json()["code"]) == (409, "DOMAIN_ORDER_NOT_PAYABLE"), again.text
    assert await _payment(container_factory, order_id) == paid


@pytest.mark.asyncio(loop_scope="session")
async def test_a_reused_transaction_id_on_a_cancelled_order_is_reported_as_reused(
    app: FastAPI, shop: Shop, provider: FakePaymentProvider
) -> None:
    # after the unique constraint started catching reuse on a payable order, `by_transaction_id` was observable only
    # on an order that can no longer be paid (mutation testing found no test sending one)
    async with _client(app) as buyer:
        await _sign_in(buyer, "reuse-cancelled")
        paid_order = await _checkout(buyer, shop)
        cancelled_order = await _checkout(buyer, shop)
        assert (await buyer.post(f"/orders/{cancelled_order}/cancel")).status_code == 204
    tx = f"tx-reuse-{paid_order}"
    assert (await provider.payment_succeeded(paid_order, amount="19.98", transaction_id=tx)).status_code == 204
    reused = await provider.payment_succeeded(cancelled_order, amount="19.98", transaction_id=tx)
    assert (reused.status_code, reused.json()["code"]) == (409, "DOMAIN_TRANSACTION_REUSED"), reused.text
    fresh = await provider.payment_succeeded(cancelled_order, amount="19.98", transaction_id=f"{tx}-new")
    assert (fresh.status_code, fresh.json()["code"]) == (409, "DOMAIN_ORDER_NOT_PAYABLE"), fresh.text


@pytest.mark.asyncio(loop_scope="session")
async def test_webhook_for_unknown_order_or_malformed_body(provider: FakePaymentProvider) -> None:
    assert (await provider.payment_succeeded(2_000_000_000, amount="1.00")).status_code == 404
    for body in [b"not json", b"[]", b'{"order_id": 1, "transaction_id": "t", "amount": 1.5}']:
        resp = await provider.send(body, provider.sign(body))
        assert resp.status_code == 422, resp.text


# ---------- Only the order's seller fulfils; others' orders look missing ----------


def _not_found(order_id: int) -> tuple[int, str, str]:
    return (404, "DOMAIN_ORDER_NOT_FOUND", f"Order {order_id} not found")


def _problem(resp: httpx.Response) -> tuple[int, str, str]:
    body = resp.json()
    return (resp.status_code, body["code"], body["detail"])


@pytest.mark.asyncio(loop_scope="session")
async def test_only_the_seller_of_the_order_fulfils(
    app: FastAPI, container_factory: AsyncContainer, provider: FakePaymentProvider
) -> None:
    async with _client(app) as seller, _client(app) as rival, _client(app) as buyer, _client(app) as anonymous:
        (product,) = (await _open_shop(seller, [("3.00", 0, 5)])).product_ids
        await _open_shop(rival, [("3.00", 0, 5)])
        await _sign_in(buyer, "fulfil")
        order_id = await _checkout_items(buyer, [(product, 1)])
        assert (await provider.payment_succeeded(order_id, amount="3.00")).status_code == 204

        for stranger in (buyer, rival):
            resp = await stranger.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "FAKE"})
            assert _problem(resp) == _not_found(order_id), resp.text
        anon = await anonymous.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "FAKE"})
        assert anon.status_code == 401, anon.text
        shipped = "SELECT status FROM orders WHERE order_id = :order_id"
        assert await _oracle(container_factory, shipped, order_id=order_id) == "PAID"

        missing = await seller.post("/orders/2000000000/fulfill", json={})
        assert _problem(missing) == _not_found(2_000_000_000)
        assert (await seller.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "T"})).status_code == 204


@pytest.mark.asyncio(loop_scope="session")
async def test_others_cannot_cancel_an_order(app: FastAPI, container_factory: AsyncContainer, shop: Shop) -> None:
    async with _client(app) as owner, _client(app) as stranger:
        await _sign_in(owner, "owner")
        await _sign_in(stranger, "stranger")
        order_id = await _checkout(owner, shop)
        resp = await stranger.post(f"/orders/{order_id}/cancel")
        assert _problem(resp) == _not_found(order_id), resp.text
        missing = await stranger.post("/orders/2000000000/cancel")
        assert _problem(missing) == _not_found(2_000_000_000)
    assert await _payment(container_factory, order_id) == UNPAID


@pytest.mark.asyncio(loop_scope="session")
async def test_product_repository_remove_deletes_the_product(app: FastAPI, container_factory: AsyncContainer) -> None:
    # audit B6 (bug 7): remove() passed the class (self.model) to session.delete instead of the product
    async with _client(app) as seller:
        shop = await _open_shop(seller, [("10.00", 0, 1)])
    product_id = shop.product_ids[0]
    async with container_factory() as scope:
        products = await scope.get(SQLProductRepository)
        product = await products.by_id(product_id)
        assert product is not None
        await products.remove(product)
        await (await scope.get(TransactionManager)).commit()
    assert await _oracle(container_factory, "SELECT count(*) FROM products WHERE product_id = :id", id=product_id) == 0


@pytest.mark.asyncio(loop_scope="session")
async def test_order_created_with_column_defaults_can_be_loaded(
    http_client: httpx.AsyncClient, container_factory: AsyncContainer
) -> None:
    # audit bug 5: server_default wrote enum *values* ('draft') while the Enum column stores *names* ('DRAFT')
    user_id = await register_user(http_client, _unique_email("defaults"))
    async with container_factory() as scope:
        engine = await scope.get(AsyncEngine)
    async with engine.begin() as conn:
        inserted = await conn.execute(
            text("INSERT INTO orders (user_id) VALUES (:user_id) RETURNING order_id"), {"user_id": user_id}
        )
        order_id: int = inserted.scalar_one()
    async with container_factory() as scope:
        order = await (await scope.get(SQLOrderRepository)).by_id(order_id)
    assert order is not None
    assert isinstance(order, DraftOrder)  # the column default is a state the mapping can load


def test_order_states_migration_converts_old_rows(postgres_container: Database, config: Config) -> None:
    name = f"migrations_{os.urandom(4).hex()}"
    admin = create_engine(postgres_container.url(), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))

    def alembic(*command: str) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "alembic", *command],
            env={**os.environ, "POSTGRES_DB": name},
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr[-3000:]

    alembic("upgrade", "5b1e0c7d2a91")  # the revision before order states
    database = create_engine(postgres_container.url(name))
    with database.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (first_name, last_name, email, hashed_password, phone)"
                " VALUES ('A', 'B', 'old@example.com', 'x', '+380501112233')"
            )
        )
        # PAID before payments were persisted (no transaction), FULFILLED, CANCELLED, and a PENDING row
        # carrying a tracking number: every one of them breaks a new CHECK unless the migration fixes it
        conn.execute(
            text(
                "INSERT INTO orders (order_id, user_id, status, payment_status, transaction_id, paid_at,"
                " delivery_status, tracking_number) VALUES"
                " (1, 1, 'PAID', 'PENDING', NULL, NULL, 'PENDING', NULL),"
                " (2, 1, 'FULFILLED', 'PAID', 'tx-2', now(), 'SHIPPED', 'TRK-2'),"
                " (3, 1, 'CANCELLED', 'PENDING', NULL, NULL, 'PENDING', NULL),"
                " (4, 1, 'PENDING_PAYMENT', 'PENDING', NULL, NULL, 'PENDING', 'stray')"
            )
        )
    alembic("upgrade", "head")
    with database.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT order_id, status, transaction_id, paid_at IS NOT NULL, shipped_at IS NOT NULL,"
                " tracking_number, cancelled_at IS NOT NULL FROM orders ORDER BY order_id"
            )
        ).all()
    assert [tuple(row) for row in rows] == [
        (1, "PAID", "legacy-1", True, False, None, False),
        (2, "FULFILLED", "tx-2", True, True, "TRK-2", False),
        (3, "CANCELLED", None, False, False, None, True),
        (4, "PENDING_PAYMENT", None, False, False, None, False),
    ]
    database.dispose()
    admin.dispose()


# ---------- catalog: value objects and typed outcomes ----------


@pytest.mark.asyncio(loop_scope="session")
async def test_catalog_rejects_impossible_values_and_reports_outcomes(app: FastAPI) -> None:
    async with _client(app) as seller, _client(app) as rival, _client(app) as buyer:
        shop = await _open_shop(seller, [("10.00", 0, 5)])
        product_id = shop.product_ids[0]
        category_id = (await seller.get(f"/products/{product_id}")).json()["category_id"]

        bad = {"name": "X", "description": None, "price": "10.00", "discount": 0, "stock_quantity": 1}
        for field, value, code in [
            ("discount", 150, "DOMAIN_DISCOUNT_INVALID"),
            ("price", "-1.00", "DOMAIN_MONEY_INVALID"),
            ("price", "1.001", "DOMAIN_MONEY_INVALID"),
            ("stock_quantity", -1, "DOMAIN_STOCK_INVALID"),
            ("name", "   ", "DOMAIN_PRODUCT_NAME_INVALID"),
        ]:
            resp = await seller.post("/products/", json={**bad, field: value, "category_id": category_id})
            assert (resp.status_code, resp.json()["code"]) == (422, code), resp.text

        # someone else's product looks like a missing one; a non-seller cannot list products
        await _open_shop(rival, [("1.00", 0, 1)])
        foreign = await rival.patch(f"/products/{product_id}", json={"discount": 10})
        assert _problem(foreign)[:2] == (404, "DOMAIN_PRODUCT_NOT_FOUND"), foreign.text
        await _sign_in(buyer, "notseller")
        denied = await buyer.post("/products/", json={**bad, "category_id": category_id})
        assert (denied.status_code, denied.json()["code"]) == (403, "APP_NOT_A_SELLER"), denied.text

        # archived products leave the listing
        assert (await seller.delete(f"/products/{product_id}")).status_code == 204
        listed = await seller.get("/products/", params={"category_id": category_id})
        assert product_id not in [product["id"] for product in listed.json()]

        # a category in use cannot be deleted (it was a 500 from the foreign key)
        in_use = await seller.delete(f"/categories/{category_id}")
        assert (in_use.status_code, in_use.json()["code"]) == (409, "DOMAIN_CATEGORY_IN_USE"), in_use.text


@pytest.mark.asyncio(loop_scope="session")
async def test_categories_need_a_session_and_cannot_form_a_cycle(app: FastAPI, anon_client: httpx.AsyncClient) -> None:
    assert (await anon_client.post("/categories/", json={"name": "Anon"})).status_code == 401
    async with _client(app) as user:
        await _sign_in(user, "cats")
        root = (await user.post("/categories/", json={"name": "Root"})).json()["id"]
        child = (await user.post("/categories/", json={"name": "Child", "parent_category_id": root})).json()["id"]
        # the root under its own child, and a category under itself
        for target, parent in ((root, child), (child, child)):
            cycle = await user.patch(f"/categories/{target}", json={"parent_category_id": parent})
            assert (cycle.status_code, cycle.json()["code"]) == (409, "DOMAIN_CATEGORY_CYCLE"), cycle.text
        other = (await user.post("/categories/", json={"name": "Other root"})).json()["id"]
        moved = await user.patch(f"/categories/{child}", json={"parent_category_id": other})
        assert moved.status_code == 204, moved.text
        assert (await user.get(f"/categories/{child}")).json()["parent_category_id"] == other
        renamed = await user.patch(f"/categories/{child}", json={"name": "Renamed", "make_root": True})
        assert renamed.status_code == 204, renamed.text
        assert (await user.get(f"/categories/{child}")).json() == {
            "id": child,
            "name": "Renamed",
            "parent_category_id": None,
        }


@pytest.mark.asyncio(loop_scope="session")
async def test_a_shop_belongs_to_whoever_opens_it(app: FastAPI, anon_client: httpx.AsyncClient) -> None:
    details = {"store_name": "S", "contact_info": "c", "return_policy": "r", "delivery_terms": "d"}
    assert (await anon_client.post("/sellers/", json=details)).status_code == 401
    async with _client(app) as owner, _client(app) as victim:
        victim_id = await _sign_in(victim, "victim")
        await _sign_in(owner, "owner")
        # audit B9: the user used to come from the body, so anyone could open a shop for anyone
        opened = await owner.post("/sellers/", json={**details, "user_id": victim_id})
        assert opened.status_code == 201, opened.text
        seller_id = opened.json()["id"]
        assert (await owner.get(f"/sellers/{seller_id}")).json()["user_id"] != victim_id
        again = await owner.post("/sellers/", json=details)
        assert (again.status_code, again.json()["code"]) == (409, "DOMAIN_ALREADY_A_SELLER"), again.text
        # someone else's shop looks missing; the owner can edit it
        foreign = await victim.patch(f"/sellers/{seller_id}", json={"store_name": "Mine now"})
        assert (foreign.status_code, foreign.json()["code"]) == (404, "DOMAIN_SELLER_NOT_FOUND"), foreign.text
        assert (await owner.patch(f"/sellers/{seller_id}", json={"store_name": "  Renamed  "})).status_code == 204
        assert (await owner.get(f"/sellers/{seller_id}")).json()["store_name"] == "Renamed"
        empty = await owner.patch(f"/sellers/{seller_id}", json={"contact_info": "   "})
        assert (empty.status_code, empty.json()["code"]) == (422, "DOMAIN_SHOP_TEXT_INVALID"), empty.text


# ---------- data-change trace: what each scenario really writes (spec.md, "Як оновлюються дані") ----------

TRACED_TABLES: Final = {
    "users": "user_id",
    "sessions": "session_id",
    "seller_profiles": "seller_id",
    "categories": "category_id",
    "products": "product_id",
    "orders": "order_id",
    "order_items": "order_id, product_id",
}

type Row = dict[str, object]
type Snapshot = dict[str, dict[str, Row]]


async def _snapshot(container: AsyncContainer) -> Snapshot:
    async with container() as scope:
        engine = await scope.get(AsyncEngine)
    snapshot: Snapshot = {}
    async with engine.connect() as conn:
        for table, key in TRACED_TABLES.items():
            # columns in the order the code declares them: a column added by a later migration sits last on disk
            columns = ", ".join(column.name for column in mapper_registry.metadata.tables[table].columns)
            rows = (await conn.execute(text(f"SELECT {columns}, ({key})::text AS _key FROM {table}"))).mappings()
            snapshot[table] = {str(row["_key"]): {k: v for k, v in row.items() if k != "_key"} for row in rows}
    return snapshot


def _mask(column: str, value: object) -> object:
    """Deterministic trace: times, ids and session tokens are masked, business values are kept."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return "<time>"
    if column == "session_id" or column.endswith("_id") or column in {"email", "hashed_password", "user_agent"}:
        return f"<{column}>"
    return str(value)


def _diff(before: Snapshot, after: Snapshot) -> list[str]:
    lines: list[str] = []
    for table in TRACED_TABLES:
        old, new = before[table], after[table]
        for key in sorted(new.keys() - old.keys()):
            values = ", ".join(f"{c}={_mask(c, v)}" for c, v in new[key].items() if v is not None)
            lines.append(f"{table}: INSERT {values}")
        for key in sorted(old.keys() - new.keys()):
            lines.append(f"{table}: DELETE")
        for key in sorted(old.keys() & new.keys()):
            changed = [c for c in new[key] if new[key][c] != old[key][c]]
            if changed:
                values = ", ".join(f"{c}: {_mask(c, old[key][c])} -> {_mask(c, new[key][c])}" for c in changed)
                lines.append(f"{table}: UPDATE {values}")
    return lines


@pytest.mark.asyncio(loop_scope="session")
async def test_data_changes_per_scenario(
    app: FastAPI, container_factory: AsyncContainer, provider: FakePaymentProvider
) -> None:
    trace: list[tuple[str, str, list[str]]] = []

    async def step(name: str, request: Awaitable[httpx.Response]) -> list[str]:
        before = await _snapshot(container_factory)
        response = await request
        assert response.status_code < 300, response.text
        changes = _diff(before, await _snapshot(container_factory))
        path = re.sub(r"/\d+(?=/|$)", "/<id>", response.request.url.path)
        trace.append((name, f"{response.request.method} {path} -> {response.status_code}", changes))
        return changes

    async with _client(app) as seller, _client(app) as buyer:
        shop = await _open_shop(seller, [("10.00", 20, 5)])  # sale price 8.00
        product = shop.product_ids[0]
        # a fixed name: the helper's default contains the user id, which differs between runs
        assert (await seller.patch(f"/products/{product}", json={"name": "Trace product"})).status_code == 204
        buyer_email = _unique_email("trace")
        await register_user(buyer, buyer_email)

        login_changes = await step(
            "вхід", buyer.post("/auth/login", json={"email": buyer_email, "password": "supersecret"})
        )
        checkout = await step(
            "checkout", buyer.post("/orders/checkout", json={"items": [{"product_id": product, "quantity": 2}]})
        )
        order_id = (await buyer.get("/orders/me")).json()[0]["id"]
        paid = await step(
            "вебхук оплати", provider.payment_succeeded(order_id, amount="16.00", transaction_id=f"tx-trace-{order_id}")
        )
        shipped = await step(
            "відвантаження", seller.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "TRK-9"})
        )
        second = await buyer.post("/orders/checkout", json={"items": [{"product_id": product, "quantity": 1}]})
        cancelled = await step("скасування", buyer.post(f"/orders/{second.json()['id']}/cancel"))
        logout = await step("вихід", buyer.post("/auth/logout"))

    if out := os.environ.get("TRACE_OUT"):
        body = ["# Data changes per scenario (generated by test_data_changes_per_scenario)", ""]
        for name, call, changes in trace:
            body += [f"## {name}", f"`{call}`", "", *(f"- `{change}`" for change in changes), ""]
        Path(out).write_text("\n".join(body), encoding="utf-8")

    # every request with a session also slides that session's expiry (sessions.expires_at)
    slide = "sessions: UPDATE expires_at: <time> -> <time>"
    assert login_changes == [
        "sessions: INSERT session_id=<session_id>, user_id=<user_id>, created_at=<time>, expires_at=<time>,"
        " user_agent=<user_agent>, ip_address=127.0.0.1"
    ]
    assert checkout == [
        slide,
        "products: UPDATE stock_quantity: 5 -> 3, updated_at: <time> -> <time>",
        "orders: INSERT order_id=<order_id>, user_id=<user_id>, status=PENDING_PAYMENT,"
        " created_at=<time>, updated_at=<time>",
        "order_items: INSERT order_id=<order_id>, product_id=<product_id>, title=Trace product, quantity=2,"
        " price_at_purchase=8.00, seller_id=<seller_id>",
    ]
    assert paid == [  # the provider has no session: nothing slides
        "orders: UPDATE status: PENDING_PAYMENT -> PAID, transaction_id: None -> <transaction_id>,"
        " paid_at: None -> <time>, updated_at: <time> -> <time>"
    ]
    assert shipped == [
        slide,
        "orders: UPDATE status: PAID -> FULFILLED, tracking_number: None -> TRK-9, shipped_at: None -> <time>,"
        " updated_at: <time> -> <time>",
    ]
    assert cancelled == [
        slide,
        "products: UPDATE stock_quantity: 2 -> 3, updated_at: <time> -> <time>",
        "orders: UPDATE status: PENDING_PAYMENT -> CANCELLED, cancelled_at: None -> <time>,"
        " updated_at: <time> -> <time>",
    ]
    assert logout == ["sessions: UPDATE revoked_at: None -> <time>"]


# ---------- written after mutation testing: behaviour no test pinned down ----------


@pytest.mark.asyncio(loop_scope="session")
async def test_owner_updates_every_product_field_and_others_cannot(app: FastAPI) -> None:
    async with _client(app) as seller, _client(app) as outsider:
        shop = await _open_shop(seller, [("10.00", 0, 5)])
        product_id = shop.product_ids[0]
        other_category = (await seller.post("/categories/", json={"name": "Other"})).json()["id"]
        changes = {
            "name": "Renamed",
            "description": "Now with a description",
            "price": "12.50",
            "discount": 10,
            "stock_quantity": 7,
            "category_id": other_category,
        }
        assert (await seller.patch(f"/products/{product_id}", json=changes)).status_code == 204
        product = (await seller.get(f"/products/{product_id}")).json()
        assert {key: product[key] for key in changes} == {**changes, "price": 12.5}

        missing_category = await seller.patch(f"/products/{product_id}", json={"category_id": 2_000_000_000})
        assert _problem(missing_category) == (404, "DOMAIN_CATEGORY_NOT_FOUND", "Category 2000000000 not found")

        for request in (
            seller.patch("/products/2000000000", json={"price": "1.00"}),
            seller.delete("/products/2000000000"),
        ):
            assert _problem(await request) == (404, "DOMAIN_PRODUCT_NOT_FOUND", "Product 2000000000 not found")
        rival_product = (await _open_shop(outsider, [("1.00", 0, 1)])).product_ids[0]  # someone else's shop
        assert _problem(await seller.patch(f"/products/{rival_product}", json={"price": "9.00"}))[0] == 404
        assert _problem(await seller.delete(f"/products/{rival_product}"))[0] == 404
        async with _client(app) as shopless:
            await _sign_in(shopless, "outsider")  # signed in, but no shop
            for request in (
                shopless.patch(f"/products/{product_id}", json={"price": "0.01"}),
                shopless.delete(f"/products/{product_id}"),
                outsider.patch(f"/products/{product_id}", json={"price": "0.01"}),  # another shop's owner
                outsider.delete(f"/products/{product_id}"),
            ):
                assert _problem(await request) == (404, "DOMAIN_PRODUCT_NOT_FOUND", f"Product {product_id} not found")
        assert (await seller.get(f"/products/{product_id}")).json()["price"] == 12.5
        assert (await outsider.get(f"/products/{rival_product}")).json()["price"] == 1.0


@pytest.mark.asyncio(loop_scope="session")
async def test_catalog_listing_filters_and_pages(app: FastAPI) -> None:
    async with _client(app) as seller:
        shop = await _open_shop(seller, [("5.00", 0, 1), ("15.00", 0, 1), ("25.00", 0, 1)])
        cheap, middle, dear = shop.product_ids
        category = (await seller.get(f"/products/{cheap}")).json()["category_id"]

        async def ids(**params: str | int) -> list[int]:
            response = await seller.get("/products/", params={"category_id": category, **params})
            return [product["id"] for product in response.json()]

        # an UPDATE moves the row to the end of the table on disk: only ORDER BY keeps the id order
        assert (await seller.patch(f"/products/{cheap}", json={"stock_quantity": 2})).status_code == 204
        assert await ids() == [cheap, middle, dear]
        unfiltered = (await seller.get("/products/", params={"min_price": "5.00", "limit": 100})).json()
        assert unfiltered, "without category_id every category is listed"
        assert await ids(min_price="15.00") == [middle, dear]
        assert await ids(max_price="15.00") == [cheap, middle]
        assert await ids(min_price="10.00", max_price="20.00") == [middle]
        assert await ids(limit=1, offset=1) == [middle]


@pytest.mark.asyncio(loop_scope="session")
async def test_sellers_and_categories_are_listed_in_id_order(app: FastAPI) -> None:
    async with _client(app) as first, _client(app) as second:
        shops = [(await _open_shop(client, [("1.00", 0, 1)])).seller_id for client in (first, second)]
        # an UPDATE moves the row to the end of the table on disk: only ORDER BY keeps the id order
        assert (await first.patch(f"/sellers/{shops[0]}", json={"contact_info": "moved"})).status_code == 204
        listed = (await first.get("/sellers/", params={"limit": 100})).json()
        ids = [seller["id"] for seller in listed]
        assert ids == sorted(ids)
        page = (await first.get("/sellers/", params={"limit": 1, "offset": ids.index(shops[1])})).json()
        assert [seller["id"] for seller in page] == [shops[1]]
        categories = [category["id"] for category in (await first.get("/categories/")).json()]
        assert categories == sorted(categories) and categories


@pytest.mark.asyncio(loop_scope="session")
async def test_the_session_cookie_is_http_only_and_same_site(anon_client: httpx.AsyncClient) -> None:
    email = _unique_email("cookie")
    await register_user(anon_client, email)
    resp = await anon_client.post("/auth/login", json={"email": email, "password": "supersecret"})
    cookie = resp.headers["set-cookie"].lower()
    assert cookie.startswith("session_id=")
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "max-age=7" in cookie  # about two hours: 7199 / 7200 seconds
    assert "expires=" in cookie


@pytest.mark.asyncio(loop_scope="session")
async def test_an_unpaid_order_cannot_be_shipped(app: FastAPI) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        shop = await _open_shop(seller, [("3.00", 0, 2)])
        await _sign_in(buyer, "unpaid")
        order_id = await _checkout_items(buyer, [(shop.product_ids[0], 1)])
        resp = await seller.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "T"})
        assert _problem(resp)[:2] == (409, "DOMAIN_ORDER_NOT_SHIPPABLE"), resp.text


@pytest.mark.asyncio(loop_scope="session")
async def test_shop_details_can_all_be_changed(app: FastAPI) -> None:
    async with _client(app) as owner:
        seller_id = (await _open_shop(owner, [("1.00", 0, 1)])).seller_id
        changes = {"contact_info": "mail me", "return_policy": "30 days", "delivery_terms": "2 days"}
        assert (await owner.patch(f"/sellers/{seller_id}", json=changes)).status_code == 204
        shop = (await owner.get(f"/sellers/{seller_id}")).json()
        assert {key: shop[key] for key in changes} == changes


@pytest.mark.asyncio(loop_scope="session")
async def test_saving_a_state_replaces_the_cached_object_in_the_same_session(
    app: FastAPI, container_factory: AsyncContainer
) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        shop = await _open_shop(seller, [("2.00", 0, 2)])
        await _sign_in(buyer, "same-session")
        order_id = await _checkout_items(buyer, [(shop.product_ids[0], 1)])
    async with container_factory() as scope:
        orders = await scope.get(SQLOrderRepository)
        pending = await orders.by_id(order_id)
        assert isinstance(pending, PendingPaymentOrder)
        paid = pending.pay(transaction_id=f"tx-same-{order_id}", amount=Money(Decimal("2.00")), now=datetime.now(UTC))
        assert isinstance(paid, PaidOrder)
        await orders.save(paid)
        again = await orders.by_id(order_id)  # same unit of work: must not return the stale pending object
        assert isinstance(again, PaidOrder)
        assert again.transaction_id == f"tx-same-{order_id}"


@pytest.mark.asyncio(loop_scope="session")
async def test_daily_revenue_covers_only_the_window_newest_day_first(
    app: FastAPI, container_factory: AsyncContainer, provider: FakePaymentProvider
) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        (product,) = (await _open_shop(seller, [("10.00", 0, 10)])).product_ids
        await _sign_in(buyer, "window")
        today, three_days_ago, last_quarter = [await _checkout_items(buyer, [(product, 1)]) for _ in range(3)]
        for order_id in (today, three_days_ago, last_quarter):
            assert (await provider.payment_succeeded(order_id, amount="10.00")).status_code == 204
        for order_id, days in ((three_days_ago, 3), (last_quarter, 90)):
            await _execute(
                container_factory,
                "UPDATE orders SET paid_at = paid_at - make_interval(days => :days) WHERE order_id = :order_id",
                days=days,
                order_id=order_id,
            )
        revenue = (await seller.get("/orders/stats/daily-revenue", params={"days": 30})).json()
        now = datetime.now(UTC)
        assert revenue == [
            {"day": now.strftime("%Y-%m-%d"), "revenue": 10.0, "orders": 1},
            {"day": (now - timedelta(days=3)).strftime("%Y-%m-%d"), "revenue": 10.0, "orders": 1},
        ]
        statuses = (await seller.get("/orders/stats/statuses")).json()
        assert statuses == {"DRAFT": 0, "PENDING_PAYMENT": 0, "PAID": 3, "FULFILLED": 0, "CANCELLED": 0}


@pytest.mark.asyncio(loop_scope="session")
async def test_category_problems_name_the_category_at_fault(app: FastAPI) -> None:
    missing = 2_000_000_000
    async with _client(app) as user:
        await _sign_in(user, "cat-problems")
        root = (await user.post("/categories/", json={"name": "Root"})).json()["id"]
        child = (await user.post("/categories/", json={"name": "Child", "parent_category_id": root})).json()["id"]

        def not_found(category_id: int) -> tuple[int, str, str]:
            return (404, "DOMAIN_CATEGORY_NOT_FOUND", f"Category {category_id} not found")

        assert _problem(await user.post("/categories/", json={"name": "X", "parent_category_id": missing})) == (
            not_found(missing)
        )
        assert _problem(await user.patch(f"/categories/{missing}", json={"name": "X"})) == not_found(missing)
        assert _problem(await user.patch(f"/categories/{child}", json={"parent_category_id": missing})) == (
            not_found(missing)
        )
        assert _problem(await user.patch(f"/categories/{root}", json={"parent_category_id": child})) == (
            409,
            "DOMAIN_CATEGORY_CYCLE",
            f"Category {child} is this category or one of its descendants",
        )
        assert _problem(await user.delete(f"/categories/{missing}")) == not_found(missing)
        assert _problem(await user.delete(f"/categories/{root}")) == (
            409,
            "DOMAIN_CATEGORY_IN_USE",
            "The category still has products or subcategories",
        )
        assert (await user.delete(f"/categories/{child}")).status_code == 204
        assert (await user.delete(f"/categories/{root}")).status_code == 204


@pytest.mark.asyncio(loop_scope="session")
async def test_opening_a_second_shop_names_the_first(app: FastAPI) -> None:
    async with _client(app) as owner:
        seller_id = (await _open_shop(owner, [("1.00", 0, 1)])).seller_id
        details = {"store_name": "S", "contact_info": "c", "return_policy": "r", "delivery_terms": "d"}
        assert _problem(await owner.post("/sellers/", json=details)) == (
            409,
            "DOMAIN_ALREADY_A_SELLER",
            f"You already have a shop ({seller_id})",
        )


# ---------- Task 2: every log line of a request carries its business-process id ----------

BP_HEADER: Final = "X-Business-Process-Id"


@pytest.mark.asyncio(loop_scope="session")
async def test_every_log_line_of_a_request_carries_its_business_process_id(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        shop = await _open_shop(seller, [("10.00", 0, 5)])
        await _sign_in(buyer, "bp")
        process_id = str(uuid.uuid4())
        caplog.handler.addFilter(CorrelationIdFilter(default_value="-"))
        caplog.set_level(logging.DEBUG)
        caplog.clear()
        resp = await buyer.post(
            "/orders/checkout",
            json={"items": [{"product_id": shop.product_ids[0], "quantity": 2}]},
            headers={BP_HEADER: process_id},
        )
    assert resp.status_code == 201, resp.text
    assert resp.headers[BP_HEADER] == process_id
    records = caplog.records
    assert records, "the request logged nothing"
    assert {getattr(record, "correlation_id", None) for record in records} == {process_id}
    database = [record.getMessage() for record in records if record.name == "marketplace.db"]
    # the database operations and their results: lock the product, take stock, store the order and its line
    assert any(line.startswith("db SELECT products") and "rows=" in line for line in database), database
    assert any(line.startswith("db UPDATE products -> rows=1") for line in database), database
    assert any(line.startswith("db INSERT orders -> rows=1") for line in database), database
    assert any(line.startswith("db INSERT order_items -> rows=1") for line in database), database
    application = [record.getMessage() for record in records if record.name.startswith("marketplace.application")]
    assert application == ["checkout: 1 line(s), total 20.00, waiting for payment"]


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize("incoming", [None, "not-a-uuid", "x" * 200])
async def test_a_business_process_id_is_issued_when_missing_or_unusable(
    anon_client: httpx.AsyncClient, incoming: str | None
) -> None:
    resp = await anon_client.get("/products/", headers={} if incoming is None else {BP_HEADER: incoming})
    issued = resp.headers[BP_HEADER]
    assert issued != incoming
    assert re.fullmatch(r"[0-9a-f]{32}", issued), issued


@pytest.mark.asyncio(loop_scope="session")
async def test_a_read_only_request_still_slides_the_session(app: FastAPI, container_factory: AsyncContainer) -> None:
    async with _client(app) as reader:
        user_id = await _sign_in(reader, "slide")
        # pretend the session was last used an hour ago
        await _execute(
            container_factory,
            "UPDATE sessions SET expires_at = now() + interval '1 hour' WHERE user_id = :user_id",
            user_id=user_id,
        )
        assert (await reader.get("/orders/me")).status_code == 200  # a query: commits nothing of its own
        left = await _oracle(
            container_factory,
            "SELECT extract(epoch FROM max(expires_at) - now())::int FROM sessions WHERE user_id = :user_id",
            user_id=user_id,
        )
    assert isinstance(left, int) and left > 7000, "the sliding expiry was not written: about 2 hours should be left"
