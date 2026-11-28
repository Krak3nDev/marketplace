from decimal import Decimal

from sqlalchemy import Dialect, Numeric
from sqlalchemy.types import TypeDecorator

from marketplace.domain.value_objects import Money

__all__ = ["MoneyType"]


class MoneyType(TypeDecorator[Money]):
    """Numeric(10, 2) in the database, Money in Python: amounts are validated on the way in and out."""

    impl = Numeric(10, 2)
    cache_ok = True

    def process_bind_param(self, value: Money | None, dialect: Dialect) -> Decimal | None:
        return None if value is None else value.amount

    def process_result_value(self, value: Decimal | None, dialect: Dialect) -> Money | None:
        return None if value is None else Money(value)
