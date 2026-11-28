from decimal import Decimal

from sqlalchemy import Dialect, Integer, Numeric
from sqlalchemy.types import TypeDecorator

from marketplace.domain.value_objects import Money, Quantity

__all__ = ["MoneyType", "QuantityType"]


class MoneyType(TypeDecorator[Money]):
    """Numeric(10, 2) in the database, Money in Python: amounts are validated on the way in and out."""

    impl = Numeric(10, 2)
    cache_ok = True

    def process_bind_param(self, value: Money | None, dialect: Dialect) -> Decimal | None:
        return None if value is None else value.amount

    def process_result_value(self, value: Decimal | None, dialect: Dialect) -> Money | None:
        return None if value is None else Money(value)


class QuantityType(TypeDecorator[Quantity]):
    """Integer in the database, Quantity in Python."""

    impl = Integer
    cache_ok = True

    def process_bind_param(self, value: Quantity | None, dialect: Dialect) -> int | None:
        return None if value is None else value.value

    def process_result_value(self, value: int | None, dialect: Dialect) -> Quantity | None:
        return None if value is None else Quantity(value)
