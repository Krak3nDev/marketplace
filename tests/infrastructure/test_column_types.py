"""Value objects reach the database as plain SQL values and come back as value objects; NULL stays NULL."""

from collections.abc import Callable
from decimal import Decimal
from typing import Final

import pytest
from sqlalchemy import create_engine
from sqlalchemy.types import TypeDecorator

from marketplace.domain.entities.category.value_objects import CategoryName
from marketplace.domain.entities.product.value_objects import ProductDescription, ProductName, StockQuantity
from marketplace.domain.entities.seller.value_objects import ShopText, StoreName
from marketplace.domain.value_objects import DiscountPercent, Money, Quantity
from marketplace.infrastructure.persistence.types import (
    CategoryNameType,
    DiscountPercentType,
    MoneyType,
    ProductDescriptionType,
    ProductNameType,
    QuantityType,
    ShopTextType,
    StockQuantityType,
    StoreNameType,
)

DIALECT: Final = create_engine("postgresql+psycopg://").dialect  # no connection is made


def _round_trip[T](column: TypeDecorator[T], value: T, raw: object) -> None:
    assert column.process_bind_param(value, DIALECT) == raw
    assert column.process_result_value(raw, DIALECT) == value
    assert column.process_bind_param(None, DIALECT) is None
    assert column.process_result_value(None, DIALECT) is None


CASES = {
    "money": lambda: _round_trip(MoneyType(), Money(Decimal("12.30")), Decimal("12.30")),
    "quantity": lambda: _round_trip(QuantityType(), Quantity(3), 3),
    "stock": lambda: _round_trip(StockQuantityType(), StockQuantity(0), 0),
    "discount": lambda: _round_trip(DiscountPercentType(), DiscountPercent(15), 15),
    "product name": lambda: _round_trip(ProductNameType(), ProductName("Widget"), "Widget"),
    "description": lambda: _round_trip(ProductDescriptionType(), ProductDescription("Blue"), "Blue"),
    "category name": lambda: _round_trip(CategoryNameType(), CategoryName("Books"), "Books"),
    "store name": lambda: _round_trip(StoreNameType(), StoreName("Shop"), "Shop"),
    "shop text": lambda: _round_trip(ShopTextType(), ShopText("Call us"), "Call us"),
}


@pytest.mark.parametrize("check", CASES.values(), ids=CASES.keys())
def test_round_trip(check: Callable[[], None]) -> None:
    check()
