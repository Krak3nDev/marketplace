"""The database steps of a deploy on a database of their own: migrate (on start), readiness, online indexes, data
updates and seed — each separate, each safe to run twice."""

import asyncio
import re
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Final

import httpx
import pytest
import pytest_asyncio
from alembic import command
from httpx import ASGITransport
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from testcontainers.postgres import PostgresContainer

from marketplace.domain.entities.category.value_objects import CategoryName
from marketplace.infrastructure.config import DbConfig, PaymentConfig
from marketplace.infrastructure.persistence.operations.data_updates import DataUpdate, run_data_updates
from marketplace.infrastructure.persistence.operations.indexes import ONLINE_INDEXES, create_indexes
from marketplace.infrastructure.persistence.operations.schema import (
    Unreachable,
    alembic_config,
    schema_state,
)
from marketplace.infrastructure.persistence.operations.seed import SEED_CATEGORIES, seed
from marketplace.main import cli
from marketplace.main.config import Config, PostgresStorage
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.integration.test_api import Database  # also points testcontainers at the local docker socket

pytestmark = pytest.mark.asyncio(loop_scope="module")

UNKNOWN_REVISION: Final = "ffffffffffff"


@pytest.fixture(scope="module")
def database() -> Iterator[DbConfig]:
    with PostgresContainer(image="postgres:16", username="test", password="test", dbname="deploy") as pg:
        db = Database(host=pg.get_container_host_ip(), port=int(pg.get_exposed_port(5432)))
        yield DbConfig.from_url(db.url("deploy"))


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def engine(database: DbConfig) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database.url)
    yield engine
    await engine.dispose()


@pytest.fixture
def on_database(database: DbConfig, monkeypatch: pytest.MonkeyPatch) -> None:
    """What the container is given: one connection string."""
    monkeypatch.setenv("DATABASE_URL", database.url)


def _client(db: DbConfig) -> httpx.AsyncClient:
    app = create_app(
        container=setup_ioc_container(Config(storage=PostgresStorage(db=db), payment=PaymentConfig(webhook_secret="s")))
    )
    return httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api")


@pytest.mark.usefixtures("on_database")
async def test_not_ready_until_migrated_and_migrating_twice_changes_nothing(database: DbConfig) -> None:
    async with _client(database) as client:
        pending = await client.get("/ready")
        assert (pending.status_code, pending.json()["status"]) == (503, "migrations pending")

        await asyncio.to_thread(cli.main, ["migrate"])
        ready = await client.get("/ready")
        assert (ready.status_code, ready.json()["status"]) == (200, "ready")

        await asyncio.to_thread(cli.main, ["migrate"])  # every start migrates: at head, nothing to do
        assert (await client.get("/ready")).json() == ready.json()


@pytest.mark.usefixtures("on_database")
async def test_an_old_version_stays_ready_and_starts_when_a_newer_version_has_migrated(
    database: DbConfig, engine: AsyncEngine
) -> None:
    await asyncio.to_thread(cli.main, ["migrate"])
    async with engine.begin() as connection:
        head = (await connection.execute(text("SELECT version_num FROM alembic_version"))).scalar_one()
        await connection.execute(text("UPDATE alembic_version SET version_num = :new"), {"new": UNKNOWN_REVISION})
    try:
        async with _client(database) as client:
            response = await client.get("/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready", "schema": [UNKNOWN_REVISION], "note": "database is ahead"}

        # a rollback / a restart of the old version: the start must not fail on a revision it does not know
        await asyncio.to_thread(cli.main, ["migrate"])
        async with engine.connect() as connection:
            assert (await connection.execute(text("SELECT version_num FROM alembic_version"))).scalar_one() == (
                UNKNOWN_REVISION
            )
    finally:
        async with engine.begin() as connection:
            await connection.execute(text("UPDATE alembic_version SET version_num = :head"), {"head": head})


async def test_not_ready_when_the_database_does_not_answer() -> None:
    nowhere = DbConfig(host="127.0.0.1", port=1, user="test", password="test", database="deploy")
    async with _client(nowhere) as client:
        response = await client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "database unreachable"
    gone = create_async_engine(nowhere.url)
    assert isinstance(await schema_state(gone), Unreachable)
    await gone.dispose()


async def _index_validity(engine: AsyncEngine) -> dict[str, bool]:
    async with engine.connect() as connection:
        rows = await connection.execute(
            text(
                "SELECT c.relname, i.indisvalid FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid"
                " WHERE c.relname = ANY(:names)"
            ),
            {"names": [index.name for index in ONLINE_INDEXES]},
        )
        return {name: valid for name, valid in rows.tuples()}


@pytest.mark.usefixtures("on_database")
async def test_online_indexes_are_built_once_rebuilt_if_invalid_and_ignored_by_alembic_check(
    engine: AsyncEngine,
) -> None:
    await asyncio.to_thread(cli.main, ["migrate"])
    names = [index.name for index in ONLINE_INDEXES]
    assert await create_indexes(engine) == names
    assert await _index_validity(engine) == dict.fromkeys(names, True)
    assert await create_indexes(engine) == []  # a second run builds nothing

    # an interrupted CONCURRENTLY build leaves an INVALID index behind: the next run replaces it
    async with engine.begin() as connection:
        await connection.execute(
            text("UPDATE pg_index SET indisvalid = false WHERE indexrelid = CAST(:name AS regclass)"),
            {"name": names[0]},
        )
    assert await create_indexes(engine) == names[:1]
    assert await _index_validity(engine) == dict.fromkeys(names, True)

    # the indexes are not in the table metadata, and `alembic check` must not ask to drop them
    await asyncio.to_thread(command.check, alembic_config())


async def test_a_data_update_runs_in_batches_until_nothing_is_left(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.execute(text("DROP TABLE IF EXISTS backfill_demo"))
        await connection.execute(
            text("CREATE TABLE backfill_demo AS SELECT n, NULL::int AS doubled FROM generate_series(1, 2500) n")
        )
    update = DataUpdate(
        name="fill doubled",
        batch_sql="UPDATE backfill_demo SET doubled = n * 2"
        " WHERE ctid IN (SELECT ctid FROM backfill_demo WHERE doubled IS NULL LIMIT :batch)",
    )
    assert await run_data_updates(engine, (update,), batch=1000) == {"fill doubled": 2500}
    assert await run_data_updates(engine, (update,), batch=1000) == {"fill doubled": 0}
    async with engine.connect() as connection:
        wrong = await connection.execute(
            text("SELECT count(*) FROM backfill_demo WHERE doubled IS DISTINCT FROM n * 2")
        )
        assert wrong.scalar_one() == 0


@pytest.mark.usefixtures("on_database")
async def test_seed_adds_the_categories_once(engine: AsyncEngine) -> None:
    assert [CategoryName(name).value for name in SEED_CATEGORIES] == list(SEED_CATEGORIES)  # valid names
    await asyncio.to_thread(cli.main, ["migrate"])
    first = await seed(engine)
    assert await seed(engine) == 0
    async with engine.connect() as connection:
        names = (
            await connection.execute(text("SELECT name FROM categories WHERE parent_category_id IS NULL ORDER BY name"))
        ).scalars()
        assert set(SEED_CATEGORIES) <= set(names)
    assert first == len(SEED_CATEGORIES)


def test_a_deploy_step_is_one_business_process(on_database: None) -> None:
    """The real console script, as the image runs it: every line of one step carries the same business-process id."""
    script = Path(sys.executable).with_name("marketplace")
    result = subprocess.run([str(script), "migrate"], capture_output=True, text=True, check=False, timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    lines = [line for line in (result.stdout + result.stderr).splitlines() if line.strip()]
    ids = {match.group(1) for line in lines if (match := re.search(r"\[bp=([^\]]+)\]", line))}
    assert lines and len(ids) == 1 and "-" not in ids, (ids, lines[:5])
