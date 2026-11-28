"""The password-hashing library as the app wires it (main/di, adr/0019): off the event loop, behind the domain port.

Runs on the in-memory storage: the wiring does not depend on the database.
"""

import asyncio
import threading
from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport
from password_hashing import AsyncPasswordHasher

from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.value_objects import Password
from marketplace.infrastructure.hasher import Hasher
from marketplace.main.config import Config, HashingConfig, MemoryStorage, PaymentConfig
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app

FAST = HashingConfig(bcrypt_rounds=4, threads=1, max_concurrent=1)
USER = {"first_name": "Hash", "last_name": "Test", "phone": "+380501112233"}


@pytest_asyncio.fixture
async def app() -> AsyncIterator[FastAPI]:
    config = Config(storage=MemoryStorage(), payment=PaymentConfig(webhook_secret="hashing-secret"), hashing=FAST)
    app = create_app(container=setup_ioc_container(config=config))
    async with app.router.lifespan_context(app):
        yield app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api")


@pytest.mark.asyncio
async def test_the_domain_port_is_the_library_behind_the_adapter(app: FastAPI) -> None:
    container = app.state.dishka_container
    hasher = await container.get(PasswordHasher)

    assert isinstance(hasher, Hasher)
    assert isinstance(await container.get(AsyncPasswordHasher), AsyncPasswordHasher)
    stored = await hasher.hash(Password("supersecret"))
    assert stored.value.startswith("$2b$04$")  # the configured cost reached the algorithm
    assert await hasher.verify(Password("supersecret"), stored) is True


@pytest.mark.asyncio
async def test_hashes_are_computed_on_the_container_s_threads_not_the_event_loop(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    import bcrypt

    threads: list[str] = []
    real = bcrypt.hashpw

    def recording(password: bytes, salt: bytes) -> bytes:
        threads.append(threading.current_thread().name)
        return real(password, salt)

    monkeypatch.setattr(bcrypt, "hashpw", recording)
    async with _client(app) as client:
        response = await client.post("/users/", json={**USER, "email": "thread@example.com", "password": "password1"})

    assert response.status_code == 201, response.text
    assert threads and all(name.startswith("password-hashing") for name in threads)
    assert threading.main_thread().name not in threads


@pytest.mark.asyncio
async def test_register_and_log_in_through_the_library(app: FastAPI) -> None:
    async with _client(app) as client:
        registered = await client.post("/users/", json={**USER, "email": "lib@example.com", "password": "password1"})
        logged_in = await client.post("/auth/login", json={"email": "lib@example.com", "password": "password1"})
        wrong = await client.post("/auth/login", json={"email": "lib@example.com", "password": "password2"})

    assert registered.status_code == 201, registered.text
    assert logged_in.status_code == 200 and "session_id" in logged_in.cookies
    assert wrong.status_code == 401


@pytest.mark.asyncio
async def test_other_requests_are_served_while_a_login_is_hashing() -> None:
    """With a slow hash (cost 13, ~0.5 s), a catalog request sent during the login still answers at once."""
    slow = HashingConfig(bcrypt_rounds=13, threads=1, max_concurrent=1)
    config = Config(storage=MemoryStorage(), payment=PaymentConfig(webhook_secret="hashing-secret"), hashing=slow)
    app = create_app(container=setup_ioc_container(config=config))
    async with app.router.lifespan_context(app), _client(app) as client:
        login = asyncio.create_task(
            client.post("/auth/login", json={"email": "buyer@example.com", "password": "supersecret"})
        )
        await asyncio.sleep(0.05)  # the login is in its hash now
        loop = asyncio.get_running_loop()
        started = loop.time()
        catalog = await client.get("/products/")
        catalog_seconds = loop.time() - started
        login_done_first = login.done()
        await login

    assert catalog.status_code == 200
    assert not login_done_first  # the catalog answered while the hash was still running
    assert catalog_seconds < 0.5
