"""Columns that hold value objects: plain SQL types in the database, validated objects in Python."""

from decimal import Decimal

from sqlalchemy import Dialect, Integer, Numeric, String, Text
from sqlalchemy.types import TypeDecorator

from marketplace.domain.entities.category.value_objects import CATEGORY_NAME_MAX_LENGTH, CategoryName
from marketplace.domain.entities.product.value_objects import (
    PRODUCT_NAME_MAX_LENGTH,
    ProductDescription,
    ProductName,
    StockQuantity,
)
from marketplace.domain.entities.seller.value_objects import (
    STORE_NAME_MAX_LENGTH,
    ShopText,
    StoreName,
)
from marketplace.domain.value_objects import DiscountPercent, Money, Quantity

__all__ = [
    "CategoryNameType",
    "DiscountPercentType",
    "MoneyType",
    "ProductDescriptionType",
    "ProductNameType",
    "QuantityType",
    "ShopTextType",
    "StockQuantityType",
    "StoreNameType",
]


class MoneyType(TypeDecorator[Money]):
    impl = Numeric(10, 2)
    cache_ok = True

    def process_bind_param(self, value: Money | None, dialect: Dialect) -> Decimal | None:
        return None if value is None else value.amount

    def process_result_value(self, value: Decimal | None, dialect: Dialect) -> Money | None:
        return None if value is None else Money(value)


class QuantityType(TypeDecorator[Quantity]):
    impl = Integer
    cache_ok = True

    def process_bind_param(self, value: Quantity | None, dialect: Dialect) -> int | None:
        return None if value is None else value.value

    def process_result_value(self, value: int | None, dialect: Dialect) -> Quantity | None:
        return None if value is None else Quantity(value)


class StockQuantityType(TypeDecorator[StockQuantity]):
    impl = Integer
    cache_ok = True

    def process_bind_param(self, value: StockQuantity | None, dialect: Dialect) -> int | None:
        return None if value is None else value.value

    def process_result_value(self, value: int | None, dialect: Dialect) -> StockQuantity | None:
        return None if value is None else StockQuantity(value)


class DiscountPercentType(TypeDecorator[DiscountPercent]):
    impl = Integer
    cache_ok = True

    def process_bind_param(self, value: DiscountPercent | None, dialect: Dialect) -> int | None:
        return None if value is None else value.value

    def process_result_value(self, value: int | None, dialect: Dialect) -> DiscountPercent | None:
        return None if value is None else DiscountPercent(value)


class ProductNameType(TypeDecorator[ProductName]):
    impl = String(PRODUCT_NAME_MAX_LENGTH)
    cache_ok = True

    def process_bind_param(self, value: ProductName | None, dialect: Dialect) -> str | None:
        return None if value is None else value.value

    def process_result_value(self, value: str | None, dialect: Dialect) -> ProductName | None:
        return None if value is None else ProductName(value)


class ProductDescriptionType(TypeDecorator[ProductDescription]):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: ProductDescription | None, dialect: Dialect) -> str | None:
        return None if value is None else value.value

    def process_result_value(self, value: str | None, dialect: Dialect) -> ProductDescription | None:
        return None if value is None else ProductDescription(value)


class CategoryNameType(TypeDecorator[CategoryName]):
    impl = String(CATEGORY_NAME_MAX_LENGTH)
    cache_ok = True

    def process_bind_param(self, value: CategoryName | None, dialect: Dialect) -> str | None:
        return None if value is None else value.value

    def process_result_value(self, value: str | None, dialect: Dialect) -> CategoryName | None:
        return None if value is None else CategoryName(value)


class StoreNameType(TypeDecorator[StoreName]):
    impl = String(STORE_NAME_MAX_LENGTH)
    cache_ok = True

    def process_bind_param(self, value: StoreName | None, dialect: Dialect) -> str | None:
        return None if value is None else value.value

    def process_result_value(self, value: str | None, dialect: Dialect) -> StoreName | None:
        return None if value is None else StoreName(value)


class ShopTextType(TypeDecorator[ShopText]):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: ShopText | None, dialect: Dialect) -> str | None:
        return None if value is None else value.value

    def process_result_value(self, value: str | None, dialect: Dialect) -> ShopText | None:
        return None if value is None else ShopText(value)
