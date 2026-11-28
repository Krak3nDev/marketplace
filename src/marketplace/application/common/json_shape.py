from collections.abc import Sequence
from typing import Final, is_typeddict

from sqlalchemy import (
    JSON,
    ColumnElement,
    ColumnOperators,
    Select,
    SQLColumnExpression,
    func,
    literal_column,
    select,
    type_coerce,
)
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.types import TypeDecorator

__all__ = ["MAX_FIELDS", "JsonShape", "json_list", "json_object"]

MAX_FIELDS: Final = 50

type Value = ColumnOperators


class JsonShape[T](TypeDecorator[T]):
    impl = JSON
    cache_ok = True


def json_object[TD](*, shape: type[TD], **fields: Value) -> ColumnElement[TD]:
    return type_coerce(build_object(shape=shape, fields=fields), JsonShape[TD]())


def json_list[TD](
    *,
    shape: type[TD],
    where: SQLColumnExpression[bool],
    order_by: SQLColumnExpression[object] | Sequence[SQLColumnExpression[object]] | None = None,
    **fields: Value,
) -> ColumnElement[list[TD]]:
    row = build_object(shape=shape, fields=fields)
    ordering = [order_by] if isinstance(order_by, SQLColumnExpression) else list(order_by or ())
    aggregated = func.json_agg(aggregate_order_by(row, *ordering) if ordering else row)
    listed = type_coerce(func.coalesce(aggregated, literal_column("'[]'::json")), JsonShape[list[TD]]())
    subquery: Select[tuple[list[TD]]] = select(listed)
    tables = subquery.columns_clause_froms
    if not tables:
        raise ValueError(f"json_list({shape.__name__}): fields need a column of the listed table")
    if not set(select(listed).where(where).get_final_froms()) - set(tables):
        raise ValueError(f"json_list({shape.__name__}): `where` must refer to the enclosing row's table")
    return subquery.where(where).correlate_except(*tables).scalar_subquery()


def build_object(*, shape: type[object], fields: dict[str, Value]) -> ColumnElement[object]:
    if not is_typeddict(shape):
        raise TypeError(f"{shape!r} is not a TypedDict")
    required: frozenset[str] = getattr(shape, "__required_keys__", frozenset())
    optional: frozenset[str] = getattr(shape, "__optional_keys__", frozenset())
    if optional:
        raise TypeError(f"{shape.__name__}: json_build_object returns every key, {sorted(optional)} must be required")
    if set(fields) != required:
        raise ValueError(f"{shape.__name__}: fields {sorted(fields)} do not match TypedDict keys {sorted(required)}")
    if len(fields) > MAX_FIELDS:
        raise ValueError(f"{shape.__name__}: {len(fields)} keys, json_build_object takes at most {MAX_FIELDS}")
    arguments: list[Value] = []
    for key, value in fields.items():
        if not key.isidentifier():
            raise ValueError(f"{shape.__name__}: key {key!r} is not an identifier")
        arguments += [literal_column(f"'{key}'"), value]
    built = func.json_build_object(*arguments)
    if len(tables := select(built).columns_clause_froms) > 1:
        raise ValueError(
            f"{shape.__name__}: fields come from {len(tables)} tables; reach other tables through json_list"
        )
    return built
