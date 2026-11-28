"""Check-then-write races end in the command's own outcome (409), not in a 500.

Each command checks first (email free? already a seller? transaction id used?) and then writes. Two requests can
both pass the check; the database's unique constraint then refuses the second write. The transaction manager (and
`SQLOrderRepository.save`, which runs its own UPDATE) turns that refusal into `UniqueViolation`, and the command
answers as if its check had seen the winner. The race is made certain with a barrier after the check: every request
has passed it before any of them writes.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Final, Protocol

import httpx
import pytest
import pytest_asyncio
from dishka import AsyncContainer
from fastapi import FastAPI
from httpx import ASGITransport
from password_hashing import AsyncPasswordHasher
from password_hashing.bcrypt_algorithm import BcryptAlgorithm
from password_hashing.runners import ExecutorRunner
from testcontainers.postgres import PostgresContainer

from marketplace.application.common.transaction_manager import UniqueViolation
from marketplace.domain.entities.user.user import User
from marketplace.domain.value_objects import Email
from marketplace.infrastructure.hasher import Hasher
from marketplace.infrastructure.memory.repositories import MemoryUserRepository
from marketplace.infrastructure.memory.seed import SEED_PASSWORD, seeded_store
from marketplace.infrastructure.memory.store import MemoryUnitOfWork
from marketplace.infrastructure.persistence.order_repo import SQLOrderRepository
from marketplace.infrastructure.persistence.seller_repo import SQLSellerRepository
from marketplace.infrastructure.persistence.user_repo import SQLUserRepository
from marketplace.main.config import Config, MemoryStorage, PaymentConfig
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.integration.fake_payment_provider import FakePaymentProvider
from tests.integration.pg import create_schema, postgres, postgres_config
from tests.integration.test_api import WEBHOOK_SECRET, _checkout_items, _client, _open_shop, _sign_in

PARALLEL: Final = 6


class Check(Protocol):
    def __call__(self, *args: object, **kwargs: object) -> Awaitable[object]: ...


def _meet_after(monkeypatch: pytest.MonkeyPatch, owner: type, name: str, parties: int) -> None:
    """The first `parties` calls of `owner.name` wait for each other after the real check; later calls do not."""
    original: Check = getattr(owner, name)
    barrier = asyncio.Barrier(parties)
    calls = 0

    async def checked_then_wait(*args: object, **kwargs: object) -> object:
        nonlocal calls
        calls += 1
        result = await original(*args, **kwargs)
        if calls <= parties:
            await barrier.wait()
        return result

    monkeypatch.setattr(owner, name, checked_then_wait)


def _registration(email: str) -> dict[str, str]:
    return {
        "first_name": "Race",
        "last_name": "Check",
        "email": email,
        "password": "supersecret",
        "phone": "+380501112233",
    }


async def _register_in_parallel(app: FastAPI, email: str) -> list[int]:
    async def register() -> int:
        async with _client(app) as client:
            return (await client.post("/users/", json=_registration(email))).status_code

    async with asyncio.timeout(60):
        return sorted(await asyncio.gather(*(register() for _ in range(PARALLEL))))


EXPECTED_REGISTRATIONS: Final = [201] + [409] * (PARALLEL - 1)


# ---------- PostgreSQL ----------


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


@pytest.mark.asyncio(loop_scope="session")
async def test_parallel_registrations_of_one_email_are_one_201_and_the_rest_409(app: FastAPI) -> None:
    assert await _register_in_parallel(app, f"race-{uuid.uuid4().hex[:8]}@example.com") == EXPECTED_REGISTRATIONS


@pytest.mark.asyncio(loop_scope="session")
async def test_registrations_that_all_passed_the_email_check_are_one_201_and_the_rest_409(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _meet_after(monkeypatch, SQLUserRepository, "is_email_unique", PARALLEL)
    assert await _register_in_parallel(app, f"race-{uuid.uuid4().hex[:8]}@example.com") == EXPECTED_REGISTRATIONS


@pytest.mark.asyncio(loop_scope="session")
async def test_opening_a_shop_twice_at_once_is_one_201_and_one_409(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    shop = {"store_name": "Race shop", "contact_info": "-", "return_policy": "-", "delivery_terms": "-"}
    async with _client(app) as seller:
        await _sign_in(seller, "race-shop")
        _meet_after(monkeypatch, SQLSellerRepository, "by_user_id", 2)
        async with asyncio.timeout(60):
            first, second = await asyncio.gather(*(seller.post("/sellers/", json=shop) for _ in range(2)))
    responses = sorted([first, second], key=lambda response: response.status_code)
    assert [response.status_code for response in responses] == [201, 409], [r.text for r in responses]
    assert responses[1].json()["code"] == "DOMAIN_ALREADY_A_SELLER"
    assert f"({responses[0].json()['id']})" in responses[1].json()["detail"]  # the shop that won


@pytest.mark.asyncio(loop_scope="session")
async def test_one_transaction_id_for_two_orders_at_once_is_one_204_and_one_409(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _client(app) as seller, _client(app) as buyer, _client(app) as provider_client:
        (product,) = (await _open_shop(seller, [("5.00", 0, 10)])).product_ids
        await _sign_in(buyer, "race-tx")
        orders = [await _checkout_items(buyer, [(product, 1)]) for _ in range(2)]
        provider = FakePaymentProvider(provider_client, WEBHOOK_SECRET)
        transaction = f"tx-race-{uuid.uuid4().hex[:8]}"
        _meet_after(monkeypatch, SQLOrderRepository, "by_transaction_id", 2)
        async with asyncio.timeout(60):
            paid = await asyncio.gather(
                *(provider.payment_succeeded(order, amount="5.00", transaction_id=transaction) for order in orders)
            )
        statuses = sorted(response.status_code for response in paid)
        mine = (await buyer.get("/orders/me")).json()
    assert statuses == [204, 409], [response.text for response in paid]
    assert next(r for r in paid if r.status_code == 409).json()["code"] == "DOMAIN_TRANSACTION_REUSED"
    assert sorted(order["status"] for order in mine if order["id"] in orders) == ["PAID", "PENDING_PAYMENT"]


# ---------- the static-data prototype: the same outcome without a database ----------


@pytest_asyncio.fixture
async def memory_app() -> AsyncIterator[FastAPI]:
    container = setup_ioc_container(
        config=Config(storage=MemoryStorage(), payment=PaymentConfig(webhook_secret="memory-race-secret"))
    )
    app = create_app(container=container)
    async with app.router.lifespan_context(app):
        yield app


@pytest.mark.asyncio
async def test_memory_registrations_that_all_passed_the_email_check_are_one_201_and_the_rest_409(
    memory_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    _meet_after(monkeypatch, MemoryUserRepository, "is_email_unique", PARALLEL)
    assert await _register_in_parallel(memory_app, "race@memory.example") == EXPECTED_REGISTRATIONS


@pytest.mark.asyncio
async def test_memory_commit_refuses_a_second_row_with_a_taken_unique_key_and_writes_nothing() -> None:
    with ThreadPoolExecutor(max_workers=1) as executor:
        runner = ExecutorRunner(executor)
        store = await seeded_store(
            Hasher(AsyncPasswordHasher(algorithm=BcryptAlgorithm(rounds=4), runner=runner, max_concurrent=1))
        )
    users_before = dict(store.users)
    winner, loser = MemoryUnitOfWork(store), MemoryUnitOfWork(store)
    for unit_of_work in (winner, loser):
        template = next(iter(store.users.values()))
        user = User(
            first_name=template.first_name,
            last_name=template.last_name,
            email=Email("same@memory.example"),
            hashed_password=template.hashed_password,
            phone=template.phone,
            registered_at=template.registered_at,
        )
        user.id = store.next_id("users")
        unit_of_work.users.put(user.id, user)
    winner.commit()
    with pytest.raises(UniqueViolation) as refused:
        loser.commit()
    assert refused.value.constraint == "uq_users_email"
    assert len(store.users) == len(users_before) + 1  # the loser wrote nothing
    assert not store.write_lock.locked()


@pytest.mark.asyncio
async def test_memory_seed_users_can_still_sign_in(memory_app: FastAPI) -> None:
    """The uniqueness check at commit does not refuse rows that were only read (a login writes a session)."""
    async with httpx.AsyncClient(transport=ASGITransport(app=memory_app), base_url="http://testserver/api") as client:
        resp = await client.post("/auth/login", json={"email": "buyer@example.com", "password": SEED_PASSWORD})
    assert resp.status_code == 200, resp.text
