from textwrap import dedent

import pytest

from tests.architecture.ast_rules import (
    Violation,
    application_sqlalchemy_violations,
    http_exception_violations,
    pydantic_import_violations,
    python_files,
    query_read_violations,
    query_result_violations,
    query_third_party_violations,
    relative,
    typed_dict_names,
)

# ---------- the real package ----------

APPLICATION = [(relative(path), path.read_text()) for path in python_files(layer="application")]
PACKAGE = [(relative(path), path.read_text()) for path in python_files()]
TYPED_DICTS = typed_dict_names(sources=[source for _, source in APPLICATION])


def _show(violations: list[Violation]) -> str:
    return "\n".join(str(violation) for violation in violations)


def test_application_imports_sqlalchemy_only_in_query_modules() -> None:
    found = [v for path, src in APPLICATION for v in application_sqlalchemy_violations(source=src, path=path)]
    assert not found, _show(found)


def test_query_modules_import_no_third_party_but_sqlalchemy() -> None:
    found = [v for path, src in APPLICATION for v in query_third_party_violations(source=src, path=path)]
    assert not found, _show(found)


def test_queries_read_only_json_shapes() -> None:
    found = [v for path, src in APPLICATION for v in query_read_violations(source=src, path=path)]
    assert not found, _show(found)


def test_queries_return_typed_dicts() -> None:
    found = [
        v for path, src in APPLICATION for v in query_result_violations(source=src, path=path, typed_dicts=TYPED_DICTS)
    ]
    assert not found, _show(found)


def test_no_pydantic_in_package() -> None:
    found = [v for path, src in PACKAGE for v in pydantic_import_violations(source=src, path=path)]
    assert not found, _show(found)


def test_http_exception_only_in_presentation() -> None:
    found = [v for path, src in PACKAGE for v in http_exception_violations(source=src, path=path)]
    assert not found, _show(found)


def test_http_exception_rule_catches_infrastructure() -> None:
    source = "from fastapi import HTTPException\n\ndef f() -> None:\n    raise HTTPException(status_code=401)\n"
    assert http_exception_violations(source=source, path="infrastructure/auth.py")
    assert not http_exception_violations(source=source, path="presentation/web/auth.py")


def test_package_has_query_modules() -> None:
    # guards against the rules silently checking nothing (e.g. a renamed layer)
    assert sum("Query" in src for _, src in APPLICATION) >= 3


# ---------- the rules themselves: a good query passes, each bad pattern is caught ----------

GOOD_QUERY = dedent(
    """
    from typing import TypedDict

    from sqlalchemy import func, select
    from sqlalchemy.ext.asyncio import AsyncSession

    from marketplace.application.common.id_provider import IdProvider
    from marketplace.application.common.json_shape import json_object
    from marketplace.infrastructure.persistence.tables.orders import orders_table


    class CountView(TypedDict):
        orders: int


    COUNT = json_object(shape=CountView, orders=func.count(orders_table.c.order_id))


    class CountMyOrdersQuery:
        def __init__(self, *, session: AsyncSession, id_provider: IdProvider) -> None:
            self._session = session
            self._id_provider = id_provider

        async def execute(self) -> CountView:
            user_id = await self._id_provider.get_current_user_id()
            return (await self._session.scalars(select(COUNT).where(orders_table.c.user_id == user_id))).one()
    """
)


def _all_rules(source: str) -> list[Violation]:
    path = "application/example.py"
    typed = typed_dict_names(sources=[source])
    return [
        *application_sqlalchemy_violations(source=source, path=path),
        *query_third_party_violations(source=source, path=path),
        *query_read_violations(source=source, path=path),
        *query_result_violations(source=source, path=path, typed_dicts=typed),
        *pydantic_import_violations(source=source, path=path),
    ]


def test_good_query_passes() -> None:
    assert _all_rules(GOOD_QUERY) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        pytest.param(
            "from sqlalchemy import func, select\n",
            "from sqlalchemy import func, select, text\n",
            "imports sqlalchemy text into a query",
            id="raw-text-import",
        ),
        pytest.param(
            "from sqlalchemy import func, select\n",
            "import sqlalchemy\nfrom sqlalchemy import func, select\n",
            "imports sqlalchemy as a module",
            id="module-import",
        ),
        pytest.param(
            "from typing import TypedDict\n",
            "from typing import TypedDict\n\nimport httpx\n",
            "third-party package httpx",
            id="third-party",
        ),
        pytest.param(
            "from typing import TypedDict\n",
            "from typing import TypedDict\n\nfrom pydantic import BaseModel\n",
            "imports pydantic",
            id="pydantic",
        ),
        pytest.param(
            "(await self._session.scalars(select(COUNT).where(orders_table.c.user_id == user_id))).one()",
            "await self._session.execute(select(COUNT))",
            "calls session.execute()",
            id="session-execute",
        ),
        pytest.param(
            "(await self._session.scalars(select(COUNT).where(orders_table.c.user_id == user_id))).one()",
            "(await self._session.scalars(select(orders_table.c.order_id))).one()",
            "reads other than select(<shape>)",
            id="select-columns",
        ),
        pytest.param(
            "(await self._session.scalars(select(COUNT).where(orders_table.c.user_id == user_id))).one()",
            "await self._session.scalars(select(COUNT))",
            "not with .all() / .one*()",
            id="unfinished-read",
        ),
        pytest.param(
            "async def execute(self) -> CountView:",
            "async def execute(self) -> dict[str, object]:",
            "returns dict[str, object], not a TypedDict",
            id="dict-result",
        ),
        pytest.param(
            "async def execute(self) -> CountView:",
            "async def execute(self) -> list[dict[str, Any]]:",
            "not a TypedDict",
            id="any-result",
        ),
        pytest.param(
            "class CountMyOrdersQuery:",
            "class TouchCommand:\n    pass\n\n\nclass CountMyOrdersQuery:",
            "imports sqlalchemy outside a query-only module",
            id="sqlalchemy-in-command-module",
        ),
    ],
)
def test_bad_query_is_caught(old: str, new: str, expected: str) -> None:
    assert GOOD_QUERY.count(old) == 1, "the example to mutate was not found"
    found = _show(_all_rules(GOOD_QUERY.replace(old, new)))
    assert expected in found, found
