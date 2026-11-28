"""Rule 10: routes, the domain and common never import SQLAlchemy or the driver (ADR 0017)."""

import pytest

from tests.architecture.ast_rules import python_files, relative, sql_free_layer_violations

PACKAGE = [(relative(path), path.read_text()) for path in python_files()]


def test_no_sql_in_routes_domain_or_common() -> None:
    found = [v for path, src in PACKAGE for v in sql_free_layer_violations(source=src, path=path)]
    assert not found, "\n".join(str(violation) for violation in found)


@pytest.mark.parametrize(
    ("path", "source", "caught"),
    [
        ("presentation/web/order.py", "from sqlalchemy import select\n", True),
        ("presentation/web/order.py", "import sqlalchemy.ext.asyncio\n", True),
        ("presentation/web/order.py", "from psycopg.errors import UniqueViolation\n", True),
        ("domain/entities/order/order.py", "from sqlalchemy.orm import Mapped\n", True),
        ("common/exceptions.py", "import psycopg\n", True),
        ("infrastructure/persistence/order_repo.py", "from sqlalchemy import select\n", False),
        ("application/order/list_my_orders.py", "from sqlalchemy import select\n", False),  # rule 1 covers it
        ("main/web_errors.py", "from sqlalchemy.exc import StatementError\n", False),
    ],
)
def test_sql_import_rule_examples(path: str, source: str, caught: bool) -> None:
    assert bool(sql_free_layer_violations(source=source, path=path)) is caught
