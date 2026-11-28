"""No database at all (nothing listens on the port): the start fails at once; a request gets one logged 503."""

import socket
import uuid

import httpx
import pytest
from httpx import ASGITransport
from sqlalchemy.exc import OperationalError

from marketplace.main.config import Config, DbConfig, PaymentConfig, PostgresStorage
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.log_capture import formatted_lines, shipped_log_output

BP_HEADER = "X-Business-Process-Id"


def _closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])  # released on exit: nothing listens there


def _unreachable() -> Config:
    db = DbConfig(host="127.0.0.1", port=_closed_port(), user="nobody", password="nothing", database="none")
    return Config(storage=PostgresStorage(db=db), payment=PaymentConfig(webhook_secret="test-webhook-secret"))


@pytest.mark.asyncio
async def test_startup_fails_fast_when_the_database_is_unreachable() -> None:
    app = create_app(container=setup_ioc_container(config=_unreachable()))
    with shipped_log_output() as output, pytest.raises(OperationalError):
        async with app.router.lifespan_context(app):
            pytest.fail("the application started without a database")
    lines = formatted_lines(output)
    assert any("CRITICAL" in line and "is unreachable at startup: OperationalError" in line for line in lines), lines


@pytest.mark.asyncio
async def test_a_request_without_a_database_is_one_logged_503_with_its_id() -> None:
    app = create_app(container=setup_ioc_container(config=_unreachable()))  # started without the lifespan check
    process = str(uuid.uuid4())
    with shipped_log_output() as output:
        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api") as client:
            response = await client.get("/products/", headers={BP_HEADER: process})
    assert response.status_code == 503, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "INFRA_DATABASE_UNAVAILABLE"
    assert response.headers[BP_HEADER] == process
    lines = formatted_lines(output)
    assert lines and all(f"[bp={process}]" in line for line in lines), lines  # one line each, no traceback
    assert any("db connection failed: OperationalError" in line for line in lines), lines
    errors = [line for line in lines if " ERROR " in line]
    assert len(errors) == 1, lines
    assert errors[0].endswith("database unavailable on GET /api/products/: OperationalError (psycopg.OperationalError)")
