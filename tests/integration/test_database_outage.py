"""The source fails while the server runs: 503 problem+json with its own code and the id, one log line, no values.

A source failure (no connection, a dropped one, no free connection in the pool) is told apart from a statement the
database refused (a bug, still 500): `is_database_unavailable` decides, `main/web_errors.py` answers.
"""

import uuid
from typing import Final

import httpx
import psycopg
import pytest
import sqlalchemy.exc
from httpx import ASGITransport

from marketplace.infrastructure.persistence.setup import is_database_unavailable
from marketplace.main.di.setup import setup_ioc_container
from marketplace.main.web_entrypoint import create_app
from tests.integration.pg import create_schema, postgres, postgres_config
from tests.log_capture import formatted_lines, shipped_log_output

BP_HEADER: Final = "X-Business-Process-Id"


def _wrapped(error: Exception) -> sqlalchemy.exc.DBAPIError:
    return sqlalchemy.exc.DBAPIError("SELECT 1", {}, error)


pytestmark = pytest.mark.own_db


@pytest.mark.parametrize(
    ("error", "unavailable"),
    [
        (_wrapped(psycopg.OperationalError("connection refused")), True),  # no SQLSTATE: never connected
        (_wrapped(psycopg.errors.AdminShutdown("terminating connection")), True),  # 57P01: the server stops
        (_wrapped(psycopg.errors.ConnectionFailure("connection failure")), True),  # class 08
        (sqlalchemy.exc.TimeoutError("QueuePool limit of size 20 overflow 200 reached"), True),  # pool exhausted
        (_wrapped(psycopg.errors.DeadlockDetected("deadlock detected")), False),  # 40P01: the statement's fault
        (_wrapped(psycopg.errors.QueryCanceled("canceling statement")), False),  # 57014: not a source failure
        (_wrapped(psycopg.errors.InvalidTextRepresentation("invalid input")), False),
        (RuntimeError("not a database error"), False),
    ],
)
def test_a_source_failure_is_told_apart_from_a_refused_statement(error: Exception, unavailable: bool) -> None:
    assert is_database_unavailable(error) is unavailable


@pytest.mark.asyncio
async def test_the_database_stopped_mid_run_is_a_503_with_its_id_and_one_line_without_values() -> None:
    with postgres() as database:
        container = setup_ioc_container(config=postgres_config(database))
        create_schema(database)
        app = create_app(container=container)
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver/api") as client:
            assert (await client.get("/products/")).status_code == 200  # the pool holds a live connection now
            database.get_wrapped_container().stop()  # the server goes away under the running application
            process = str(uuid.uuid4())
            with shipped_log_output() as output:
                response = await client.get("/products/", headers={BP_HEADER: process})
        await container.close()
    assert response.status_code == 503, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "INFRA_DATABASE_UNAVAILABLE"
    assert response.headers[BP_HEADER] == process
    lines = formatted_lines(output)
    assert lines and all(f"[bp={process}]" in line for line in lines), lines
    errors = [line for line in lines if " ERROR " in line]
    assert len(errors) == 1 and "database unavailable on GET /api/products/: OperationalError" in errors[0], lines
    assert "Traceback" not in "\n".join(lines) and "password" not in "\n".join(lines).lower()
