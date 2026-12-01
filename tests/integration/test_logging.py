"""Task 2: the shipped logging.json puts the business-process id on every line, values never reach the log.

Unlike test_api's log test, nothing here attaches the filter by hand: logging is configured from the file the
application ships (`setup_logging()` = `dictConfig(logging.json)`), and the console handler's output is read.
"""

import logging
import logging.config
import os
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Final

import pytest
import pytest_asyncio
import uvicorn.config
from asgi_correlation_id import correlation_id
from dishka import AsyncContainer
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from testcontainers.postgres import PostgresContainer

from marketplace.domain.value_objects import Email
from marketplace.infrastructure.persistence.setup import describe_statement
from marketplace.infrastructure.persistence.user_repo import SQLUserRepository
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.log import setup_logging
from marketplace.main.web_entrypoint import create_app
from tests.integration.pg import create_schema, postgres, postgres_config
from tests.integration.test_api import _client, _open_shop, _sign_in
from tests.log_capture import formatted_lines, shipped_log_output

BP_HEADER: Final = "X-Business-Process-Id"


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


# ---------- the SQL line names the verb and the tables, never values ----------


@pytest.mark.parametrize(
    ("statement", "described"),
    [
        ("SELECT users.user_id FROM users WHERE users.email_value = %(email_value_1)s", "SELECT users"),
        (
            "SELECT json_build_object('id', order_totals.order_id) AS anon_1 FROM (SELECT orders.order_id AS order_id"
            " FROM orders LEFT OUTER JOIN order_items ON order_items.order_id = orders.order_id"
            " GROUP BY orders.order_id) AS order_totals WHERE order_totals.user_id = %(user_id_1)s",
            "SELECT orders,order_items",
        ),
        ("SELECT extract(epoch FROM max(expires_at) - now())::int FROM sessions", "SELECT sessions"),
        ("SELECT now()", "SELECT"),
        ("INSERT INTO orders (user_id) VALUES (%(user_id)s) RETURNING orders.order_id", "INSERT orders"),
        ("UPDATE products SET stock_quantity=%(stock)s WHERE products.product_id = %(id)s", "UPDATE products"),
        ("DELETE FROM categories WHERE categories.category_id = %(id)s", "DELETE categories"),
    ],
)
def test_a_statement_is_described_by_its_verb_and_tables(statement: str, described: str) -> None:
    assert describe_statement(statement) == described


# ---------- every line of a request carries its id: app, SQL, COMMIT / ROLLBACK, failures ----------


@pytest.mark.asyncio(loop_scope="session")
async def test_shipped_config_puts_the_business_process_id_on_every_line(app: FastAPI) -> None:
    async with _client(app) as seller, _client(app) as buyer:
        shop = await _open_shop(seller, [("10.00", 0, 3)])
        await _sign_in(buyer, "shipped")
        checkout, too_many, mine = (str(uuid.uuid4()) for _ in range(3))
        with shipped_log_output() as output:
            bought = await buyer.post(
                "/orders/checkout",
                json={"items": [{"product_id": shop.product_ids[0], "quantity": 1}]},
                headers={BP_HEADER: checkout},
            )
            refused = await buyer.post(
                "/orders/checkout",
                json={"items": [{"product_id": shop.product_ids[0], "quantity": 100}]},
                headers={BP_HEADER: too_many},
            )
            listed = await buyer.get("/orders/me", headers={BP_HEADER: mine})
    assert (bought.status_code, refused.status_code, listed.status_code) == (201, 409, 200)
    lines = formatted_lines(output)
    assert lines, "nothing was logged"
    by_process = {
        process: [line for line in lines if f"[bp={process}]" in line] for process in (checkout, too_many, mine)
    }
    assert sum(len(found) for found in by_process.values()) == len(lines), "a line without its request's id"

    bought_lines = "\n".join(by_process[checkout])
    assert "marketplace.application.order.checkout_order" in bought_lines  # the application's own line
    assert "db UPDATE products -> rows=1" in bought_lines  # a statement and its result
    assert "db INSERT orders -> rows=1" in bought_lines
    assert "db COMMIT" in bought_lines
    refused_lines = "\n".join(by_process[too_many])
    # nothing of the refused order is written: no stock update, its transaction rolled back
    assert "db UPDATE products" not in refused_lines and "db ROLLBACK" in refused_lines
    assert any("db SELECT orders,order_items -> rows=" in line for line in by_process[mine])  # a subquery's tables


def test_uvicorn_lines_go_through_the_same_handler_even_without_log_config() -> None:
    # `uvicorn app:main --factory` without --log-config: uvicorn installs its own handlers first,
    # then the app factory loads logging.json, which must take uvicorn's loggers over
    logging.config.dictConfig(uvicorn.config.LOGGING_CONFIG)
    with shipped_log_output() as output:
        token = correlation_id.set("uvicorn-check")
        try:
            logging.getLogger("uvicorn.access").info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", "/x", "1.1", 200)
            logging.getLogger("uvicorn.error").info("Application startup complete.")
        finally:
            correlation_id.reset(token)
    lines = formatted_lines(output)
    assert len(lines) == 2 and all("[bp=uvicorn-check]" in line for line in lines), lines
    setup_logging()


# ---------- a failed statement: one line, no values, the id in the 500 response ----------


@pytest.mark.asyncio(loop_scope="session")
async def test_a_failed_statement_logs_no_values_and_the_500_carries_the_id(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = f"leak-{os.urandom(4).hex()}@example.com"

    async def failing_check(self: SQLUserRepository, email: Email) -> bool:
        # a statement PostgreSQL refuses with the bound value in its own message (any 500 from the database)
        try:
            await self._session.execute(text("SELECT CAST(:email AS integer)"), {"email": email.value})
        except DBAPIError as refused:
            assert sentinel in str(refused)  # the driver's message repeats the value: it must not be logged
            raise
        raise AssertionError("PostgreSQL accepted an email as an integer")

    monkeypatch.setattr(SQLUserRepository, "is_email_unique", failing_check)
    process = str(uuid.uuid4())
    with shipped_log_output() as output:
        async with _client(app) as second:
            response = await second.post(
                "/users/",
                json={
                    "first_name": "Leak",
                    "last_name": "Check",
                    "email": sentinel,
                    "password": "sentinel-password",
                    "phone": "+380501112233",
                },
                headers={BP_HEADER: process},
            )
    assert response.status_code == 500, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "INFRA_SERVER_UNEXPECTED"
    assert response.headers[BP_HEADER] == process
    lines = formatted_lines(output)
    assert lines and all(f"[bp={process}]" in line for line in lines), lines  # no traceback continuation lines
    logged = "\n".join(lines)
    assert "db SELECT failed: InvalidTextRepresentation" in logged
    assert (
        "unexpected error on POST /api/users/: DataError (psycopg.errors.InvalidTextRepresentation) in db SELECT"
        in logged
    )
    assert sentinel not in logged and "sentinel-password" not in logged and "Traceback" not in logged


@pytest.mark.asyncio(loop_scope="session")
async def test_bound_parameters_are_hidden_but_a_driver_message_can_repeat_a_value(container: AsyncContainer) -> None:
    """Why the 500 line logs types only: hide_parameters drops SQLAlchemy's parameter list, not the driver's DETAIL."""
    engine = await container.get(AsyncEngine)
    sentinel = f"repeat-{os.urandom(4).hex()}@example.com"
    with pytest.raises(DBAPIError) as failure:
        async with engine.begin() as connection:
            await connection.execute(text("CREATE TEMPORARY TABLE probe (email text UNIQUE)"))
            for _ in range(2):
                await connection.execute(text("INSERT INTO probe VALUES (:email)"), {"email": sentinel})
    message = str(failure.value)
    assert "[SQL parameters hidden due to hide_parameters=True]" in message and "[parameters:" not in message
    assert f"Key (email)=({sentinel}) already exists" in message  # PostgreSQL's own text: never logged
