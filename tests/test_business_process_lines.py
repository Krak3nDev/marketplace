"""Which lines carry which id: every line of a request its own, the start-up and the shutdown one each.

Runs on the static-data prototype (no database), with logging configured from the shipped logging.json.
"""

import re
from typing import Final

import httpx
import pytest
from httpx import ASGITransport

from marketplace.main.config import Config, MemoryStorage, PaymentConfig
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.log_capture import formatted_lines, shipped_log_output

BP_HEADER: Final = "X-Business-Process-Id"
TAG: Final = re.compile(r"\[bp=([^\]]+)\]")


def _app_config() -> Config:
    return Config(storage=MemoryStorage(), payment=PaymentConfig(webhook_secret="lines-secret"))


@pytest.mark.asyncio
@pytest.mark.parametrize("incoming", ["not-a-uuid4", ""], ids=["an unusable incoming id", "no incoming id"])
async def test_every_line_of_a_request_carries_the_id_it_was_answered_with(incoming: str) -> None:
    """A rejected incoming id used to log 'Generated new request ID' with bp=- before the new id was set."""
    # no lifespan here: it would leave its own id in this task, and a line without the request's id would hide
    app = create_app(container=setup_ioc_container(config=_app_config()))
    with shipped_log_output() as output:
        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver/api") as client:
            response = await client.get("/products/", headers={BP_HEADER: incoming} if incoming else {})
    assert response.status_code == 200, response.text
    process = response.headers[BP_HEADER]
    assert process != incoming
    lines = formatted_lines(output)
    assert lines and all(f"[bp={process}]" in line for line in lines), lines


@pytest.mark.asyncio
async def test_the_start_up_and_the_shutdown_each_have_an_id_of_their_own() -> None:
    app = create_app(container=setup_ioc_container(config=_app_config()))
    with shipped_log_output() as output:
        async with app.router.lifespan_context(app):
            pass
    lines = formatted_lines(output)
    startup = [line for line in lines if "storage: in-memory prototype" in line]
    shutdown = [line for line in lines if "shutdown: closing" in line]
    assert len(startup) == 1 and len(shutdown) == 1, lines
    ids = {TAG.findall(startup[0])[0], TAG.findall(shutdown[0])[0]}
    assert len(ids) == 2 and "-" not in ids, lines
