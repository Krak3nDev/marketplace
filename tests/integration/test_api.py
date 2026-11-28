import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import AsyncIterator, Iterator

import httpx
import pytest
import pytest_asyncio
from dishka import AsyncContainer
from fastapi import FastAPI
from httpx import ASGITransport
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
from testcontainers.postgres import PostgresContainer

from marketplace.infrastructure.persistence.tables import base as tables_base
from marketplace.main.config import Config, load_config
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app

# ---------- Containers & config ----------


def _ensure_docker_host() -> None:
    """Pick a reachable docker socket for testcontainers."""
    os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")
    if os.environ.get("DOCKER_HOST"):
        return
    candidates = [
        Path.home() / ".colima/default/docker.sock",  # macOS Colima (default here)
        Path("/var/run/docker.sock"),  # linux / docker desktop
        Path.home() / ".docker/run/docker.sock",  # docker desktop on mac
        Path.home() / ".orbstack/run/docker.sock",  # OrbStack
    ]
    for sock in candidates:
        if sock.exists():
            os.environ["DOCKER_HOST"] = f"unix://{sock}"
            return
    raise RuntimeError(
        "Docker daemon socket not found. Please set DOCKER_HOST explicitly, "
        "e.g. export DOCKER_HOST=unix://$HOME/.colima/default/docker.sock"
    )


_ensure_docker_host()


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[PostgresContainer]:
    with PostgresContainer(
        image="postgres:16",
        username="test",
        password="test",
        dbname="marketplace",
        driver="psycopg",
    ) as pg:
        yield pg


@pytest.fixture(scope="session")
def config(postgres_container: PostgresContainer) -> Config:
    host = postgres_container.get_container_host_ip()
    port = int(postgres_container.get_exposed_port(5432))

    os.environ["POSTGRES_HOST"] = host
    os.environ["POSTGRES_PORT"] = str(port)
    os.environ["POSTGRES_USER"] = "test"
    os.environ["POSTGRES_PASSWORD"] = "test"
    os.environ["POSTGRES_DB"] = "marketplace"

    return load_config()


@pytest.fixture(scope="session")
def container_factory(config: Config) -> AsyncContainer:
    return setup_ioc_container(config=config)


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def prepare_schema(container_factory: AsyncContainer) -> AsyncIterator[None]:
    async with container_factory() as scope:
        engine = await scope.get(AsyncEngine)
    # wait for DB to be ready
    for attempt in range(20):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(tables_base.mapper_registry.metadata.create_all)
            break
        except Exception:  # OperationalError etc.
            if attempt == 19:
                raise
            await asyncio.sleep(0.5)
    yield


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


async def _checkout(client: httpx.AsyncClient) -> int:
    checkout_payload = {
        "items": [
            {
                "product_id": 1,
                "quantity": 2,
                "price_at_purchase": "9.99",
                "title": "Widget",
            }
        ]
    }
    resp = await client.post("/orders/checkout", json=checkout_payload)
    assert resp.status_code == 201, resp.text
    created_id: int = resp.json()["id"]
    return created_id


@pytest.mark.asyncio(loop_scope="session")
async def test_checkout_creates_order(http_client: httpx.AsyncClient) -> None:
    email = _unique_email("checkout")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    order_id = await _checkout(http_client)
    assert isinstance(order_id, int)


@pytest.mark.asyncio(loop_scope="session")
async def test_orders_me_returns_orders(
    http_client: httpx.AsyncClient,
) -> None:
    email = _unique_email("ordersme")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    order_id = await _checkout(http_client)

    resp = await http_client.get("/orders/me")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert any(o["id"] == order_id for o in data)


@pytest.mark.asyncio(loop_scope="session")
async def test_status_stats_returns_dict(
    http_client: httpx.AsyncClient,
) -> None:
    email = _unique_email("stats")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    await _checkout(http_client)

    resp = await http_client.get("/orders/stats/statuses")
    assert resp.status_code == 200, resp.text
    stats = resp.json()
    assert isinstance(stats, dict)
    assert sum(stats.values()) >= 1


@pytest.mark.asyncio(loop_scope="session")
async def test_daily_revenue_returns_list(
    http_client: httpx.AsyncClient,
) -> None:
    email = _unique_email("revenue")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    await _checkout(http_client)

    resp = await http_client.get("/orders/stats/daily-revenue")
    assert resp.status_code == 200, resp.text
    revenue = resp.json()
    assert isinstance(revenue, list)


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
    payload = {**VALID_USER, "email": "Mixed.Case@EXAMPLE.COM", "first_name": "  Ann  "}
    assert (await http_client.post("/users/", json=payload)).status_code == 201
    login = await http_client.post(
        "/auth/login", json={"email": "Mixed.Case@example.com", "password": VALID_USER["password"]}
    )
    assert login.status_code < 300, login.text


@pytest.mark.asyncio(loop_scope="session")
@pytest.mark.parametrize(("quantity", "price"), [(0, "9.99"), (-1, "9.99"), (1, "0"), (1, "-5.00")])
async def test_checkout_rejects_non_positive_quantity_or_price(
    http_client: httpx.AsyncClient, quantity: int, price: str
) -> None:
    email = _unique_email(f"bounds{quantity}{price}")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    item = {"product_id": 1, "quantity": quantity, "price_at_purchase": price, "title": "Widget"}
    resp = await http_client.post("/orders/checkout", json={"items": [item]})
    assert resp.status_code == 422, resp.text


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


async def _oracle(container: AsyncContainer, sql: str, **params: object) -> object:
    async with container() as scope:
        engine = await scope.get(AsyncEngine)
    async with engine.connect() as conn:
        value = (await conn.execute(text(sql), params)).scalar_one()
    return json.loads(json.dumps(value))


async def _checkout_items(client: httpx.AsyncClient, items: list[tuple[int, int, str]]) -> int:
    payload = {
        "items": [
            {"product_id": product_id, "quantity": quantity, "price_at_purchase": price, "title": f"P{product_id}"}
            for product_id, quantity, price in items
        ]
    }
    resp = await client.post("/orders/checkout", json=payload)
    assert resp.status_code == 201, resp.text
    order_id: int = resp.json()["id"]
    return order_id


@pytest.mark.asyncio(loop_scope="session")
async def test_read_models_match_legacy_sql(http_client: httpx.AsyncClient, container_factory: AsyncContainer) -> None:
    email = _unique_email("parity")
    user_id = await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    paid = await _checkout_items(http_client, [(1, 2, "9.99"), (2, 1, "100.50")])
    await _checkout_items(http_client, [(3, 3, "0.10")])
    cancelled = await _checkout_items(http_client, [(4, 1, "5.00")])
    assert (await http_client.post(f"/orders/{paid}/pay", json={"transaction_id": "tx-parity"})).status_code == 204
    assert (await http_client.post(f"/orders/{cancelled}/cancel")).status_code == 204

    my_orders = (await http_client.get("/orders/me")).json()
    assert my_orders == await _oracle(container_factory, LEGACY_USER_ORDERS_SQL, user_id=user_id)
    assert len(my_orders) == 3

    stats = (await http_client.get("/orders/stats/statuses")).json()
    # the rewrite reports every status (0 when absent); the legacy SQL only present ones
    assert {status: n for status, n in stats.items() if n} == await _oracle(container_factory, LEGACY_STATUS_STATS_SQL)

    revenue = (await http_client.get("/orders/stats/daily-revenue", params={"days": 30})).json()
    since = datetime.now(timezone.utc) - timedelta(days=30)
    assert revenue == await _oracle(container_factory, LEGACY_DAILY_REVENUE_SQL, since=since)
    assert revenue, "the paid order must show up in daily revenue"


@pytest.mark.asyncio(loop_scope="session")
async def test_pay_and_fulfill_persist_payment_and_delivery(
    http_client: httpx.AsyncClient, container_factory: AsyncContainer
) -> None:
    email = _unique_email("persist")
    await register_user(http_client, email)
    await login(http_client, email, "supersecret")
    order_id = await _checkout_items(http_client, [(1, 1, "3.00")])
    assert (await http_client.post(f"/orders/{order_id}/pay", json={"transaction_id": "tx-1"})).status_code == 204
    fulfil = await http_client.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "TRK-1"})
    assert fulfil.status_code == 204, fulfil.text
    row = await _oracle(
        container_factory,
        "SELECT json_build_object('payment', payment_status, 'tx', transaction_id, 'paid', paid_at IS NOT NULL,"
        " 'delivery', delivery_status, 'tracking', tracking_number) FROM orders WHERE order_id = :order_id",
        order_id=order_id,
    )
    assert row == {"payment": "PAID", "tx": "tx-1", "paid": True, "delivery": "SHIPPED", "tracking": "TRK-1"}


# ---------- audit bugs (each test failed before its fix) ----------

REPO_ROOT = Path(__file__).resolve().parents[2]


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


def test_alembic_upgrade_head_on_empty_database(postgres_container: PostgresContainer, config: Config) -> None:
    name = f"migrations_{os.urandom(4).hex()}"
    admin = create_engine(postgres_container.get_connection_url(), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env={**os.environ, "POSTGRES_DB": name},
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-3000:]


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
