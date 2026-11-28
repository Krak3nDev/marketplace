"""Task 2 prototype: every main scenario through the HTTP API with MARKETPLACE_STORAGE=memory — no database.

Nothing here starts PostgreSQL or imports test_api; the app runs on static seed data (infrastructure/memory/seed.py).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
import pytest_asyncio
from dishka import AsyncContainer
from fastapi import FastAPI
from httpx import ASGITransport

from marketplace.infrastructure.memory.seed import SEED_PASSWORD
from marketplace.main.config import STORAGE_ENV, Config, MemoryStorage, PaymentConfig, load_config
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.integration.fake_payment_provider import FakePaymentProvider

SECRET = "memory-webhook-secret"
NO_ORDERS = {"DRAFT": 0, "PENDING_PAYMENT": 0, "PAID": 0, "FULFILLED": 0, "CANCELLED": 0}


@pytest_asyncio.fixture
async def app() -> AsyncIterator[FastAPI]:
    """A fresh store per test, started like the server starts it (the lifespan seeds the store)."""
    container: AsyncContainer = setup_ioc_container(
        config=Config(storage=MemoryStorage(), payment=PaymentConfig(webhook_secret=SECRET))
    )
    app = create_app(container=container)
    async with app.router.lifespan_context(app):
        yield app


@asynccontextmanager
async def _client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api") as client:
        yield client


async def _sign_in(client: httpx.AsyncClient, email: str, password: str = SEED_PASSWORD) -> None:
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text


def test_the_storage_is_chosen_by_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(STORAGE_ENV, "memory")
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", SECRET)
    for name in ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.delenv(name, raising=False)  # the prototype needs no database settings at all
    assert isinstance(load_config().storage, MemoryStorage)
    monkeypatch.setenv(STORAGE_ENV, "sqlite")
    with pytest.raises(RuntimeError, match="must be 'postgres' or 'memory'"):
        load_config()


@pytest.mark.asyncio
async def test_static_seed_data_is_served_without_a_database(app: FastAPI) -> None:
    async with _client(app) as anonymous:
        products = (await anonymous.get("/products/")).json()
        categories = (await anonymous.get("/categories/")).json()
        sellers = (await anonymous.get("/sellers/")).json()
        filtered = (await anonymous.get("/products/", params={"category_id": 2, "max_price": "10.00"})).json()
    assert [product["name"] for product in products] == ["USB-C cable", "Phone case", "Python book"]
    assert [category["name"] for category in categories] == ["Electronics", "Phone accessories", "Books"]
    assert [seller["store_name"] for seller in sellers] == ["Demo Store"]
    assert [product["name"] for product in filtered] == ["USB-C cable"]


@pytest.mark.asyncio
async def test_every_main_scenario_runs_over_http_in_memory(app: FastAPI) -> None:
    async with _client(app) as seller, _client(app) as buyer, _client(app) as provider_client:
        provider = FakePaymentProvider(provider_client, SECRET)

        # account: register, log in (session cookie), log out; without a session: 401
        registered = await seller.post(
            "/users/",
            json={
                "first_name": "Nina",
                "last_name": "Shop",
                "email": "nina@example.com",
                "password": "nina-password",
                "phone": "+380671112233",
            },
        )
        assert registered.status_code == 201, registered.text
        taken = await buyer.post("/users/", json=_user("nina@example.com"))
        assert taken.status_code == 409, taken.text
        await _sign_in(seller, "nina@example.com", "nina-password")

        # shop, categories (a tree without cycles), products: create, update, archive, list and filter
        shop = await seller.post(
            "/sellers/",
            json={"store_name": "Nina's", "contact_info": "-", "return_policy": "-", "delivery_terms": "-"},
        )
        assert shop.status_code == 201, shop.text
        shop_id = shop.json()["id"]
        assert (await seller.patch(f"/sellers/{shop_id}", json={"store_name": "Nina's Shop"})).status_code == 204
        parent = (await seller.post("/categories/", json={"name": "Garden"})).json()["id"]
        child = (await seller.post("/categories/", json={"name": "Tools", "parent_category_id": parent})).json()["id"]
        cycle = await seller.patch(f"/categories/{parent}", json={"parent_category_id": child})
        assert cycle.status_code == 409, cycle.text
        assert (await seller.delete(f"/categories/{parent}")).status_code == 409  # still has a child
        created = []
        for name, price, stock in (("Spade", "20.00", 5), ("Rake", "12.50", 5), ("Hose", "8.00", 5)):
            resp = await seller.post(
                "/products/",
                json={
                    "name": name,
                    "description": None,
                    "price": price,
                    "discount": 0,
                    "stock_quantity": stock,
                    "category_id": child,
                },
            )
            assert resp.status_code == 201, resp.text
            created.append(resp.json()["id"])
        spade, rake, hose = created
        assert (await seller.patch(f"/products/{spade}", json={"discount": 10})).status_code == 204
        assert (await seller.delete(f"/products/{hose}")).status_code == 204  # archived, no longer listed
        listed = (await buyer.get("/products/", params={"category_id": child})).json()
        assert [(product["name"], product["discount"]) for product in listed] == [("Spade", 10), ("Rake", 0)]
        cheap = (await buyer.get("/products/", params={"category_id": child, "max_price": "15.00"})).json()
        assert [product["name"] for product in cheap] == ["Rake"]

        # checkout at catalog prices (discount applied, stock reserved), paid only by the signed webhook
        await _sign_in(buyer, "buyer@example.com")
        assert (await buyer.get("/orders/me")).json() == []
        order = await buyer.post("/orders/checkout", json={"items": [{"product_id": spade, "quantity": 2}]})
        assert order.status_code == 201, order.text
        order_id = order.json()["id"]
        assert (await buyer.get(f"/products/{spade}")).json()["stock_quantity"] == 3
        too_many = await buyer.post("/orders/checkout", json={"items": [{"product_id": rake, "quantity": 6}]})
        assert too_many.status_code == 409, too_many.text
        unsigned = await provider.send(b'{"order_id": 1}', None)
        assert unsigned.status_code == 401, unsigned.text
        paid = await provider.payment_succeeded(order_id, amount="36.00", transaction_id="tx-memory-1")
        assert paid.status_code == 204, paid.text
        again = await provider.payment_succeeded(order_id, amount="36.00", transaction_id="tx-memory-1")
        assert again.status_code == 204, again.text  # a repeated notification is acknowledged, nothing changes

        # only the seller of the order ships it; an unpaid order is cancelled and its stock comes back
        assert (await buyer.post(f"/orders/{order_id}/fulfill", json={})).status_code == 404
        shipped = await seller.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "TRK-1"})
        assert shipped.status_code == 204, shipped.text
        second = (await buyer.post("/orders/checkout", json={"items": [{"product_id": rake, "quantity": 1}]})).json()
        assert (await seller.post(f"/orders/{second['id']}/cancel")).status_code == 404  # not the seller's to cancel
        assert (await buyer.post(f"/orders/{second['id']}/cancel")).status_code == 204
        assert (await buyer.get(f"/products/{rake}")).json()["stock_quantity"] == 5

        mine = (await buyer.get("/orders/me")).json()
        assert [(o["id"], o["status"], o["total_amount"], o["items_count"]) for o in mine] == [
            (second["id"], "CANCELLED", 12.5, 1),
            (order_id, "FULFILLED", 36.0, 2),
        ]

        # seller statistics: own shop only; a buyer is not a seller
        assert (await seller.get("/orders/stats/statuses")).json() == {**NO_ORDERS, "FULFILLED": 1, "CANCELLED": 1}
        revenue = (await seller.get("/orders/stats/daily-revenue", params={"days": 7})).json()
        assert [(day["revenue"], day["orders"]) for day in revenue] == [(36.0, 1)]
        assert (await buyer.get("/orders/stats/statuses")).status_code == 403

        # log out ends the session
        assert (await buyer.post("/auth/logout")).status_code == 200
        assert (await buyer.get("/orders/me")).status_code == 401


def _user(email: str) -> dict[str, str]:
    return {"first_name": "A", "last_name": "B", "email": email, "password": "password-1", "phone": "+380501112233"}


@pytest.mark.asyncio
async def test_a_failed_command_leaves_nothing_behind(app: FastAPI) -> None:
    """Like a rolled-back transaction: a checkout refused on its second line keeps the first line's stock."""
    async with _client(app) as buyer:
        await _sign_in(buyer, "buyer@example.com")
        refused = await buyer.post(
            "/orders/checkout",
            json={"items": [{"product_id": 1, "quantity": 1}, {"product_id": 3, "quantity": 11}]},  # 10 books
        )
        assert refused.status_code == 409, refused.text
        assert (await buyer.get("/products/1")).json()["stock_quantity"] == 100
        assert (await buyer.get("/orders/me")).json() == []
