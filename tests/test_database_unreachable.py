"""No database at all (nothing listens on the port): the start fails at once."""

import socket

import pytest
from sqlalchemy.exc import OperationalError

from marketplace.main.config import Config, DbConfig, PaymentConfig, PostgresStorage
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.log_capture import formatted_lines, shipped_log_output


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
