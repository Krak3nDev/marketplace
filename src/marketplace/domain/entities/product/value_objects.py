from dataclasses import dataclass
from typing import Final

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue
from marketplace.domain.value_objects import QUANTITY_MAX, Quantity

__all__ = ["DESCRIPTION_MAX_LENGTH", "PRODUCT_NAME_MAX_LENGTH", "ProductDescription", "ProductName", "StockQuantity"]

PRODUCT_NAME_MAX_LENGTH: Final = 255
DESCRIPTION_MAX_LENGTH: Final = 10_000


@dataclass(frozen=True, slots=True)
class ProductName:
    """Trimmed, 1-255 characters."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not 1 <= len(trimmed) <= PRODUCT_NAME_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_PRODUCT_NAME_INVALID,
                message=f"Product name must be 1-{PRODUCT_NAME_MAX_LENGTH} characters",
            )
        object.__setattr__(self, "value", trimmed)

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class ProductDescription:
    """Trimmed, 1-10 000 characters; "no description" is None, never an empty string."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not 1 <= len(trimmed) <= DESCRIPTION_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_DESCRIPTION_INVALID,
                message=f"Description must be 1-{DESCRIPTION_MAX_LENGTH} characters (omit it for none)",
            )
        object.__setattr__(self, "value", trimmed)


@dataclass(frozen=True, slots=True, order=True)
class StockQuantity:
    """Units on hand: zero or more."""

    value: int

    def __post_init__(self) -> None:
        if not 0 <= self.value <= QUANTITY_MAX:
            raise InvalidValue(code=ErrorCode.DOMAIN_STOCK_INVALID, message=f"Stock must be 0-{QUANTITY_MAX}")

    def covers(self, quantity: Quantity) -> bool:
        return quantity.value <= self.value

    def minus(self, quantity: Quantity) -> "StockQuantity":
        return StockQuantity(self.value - quantity.value)

    def plus(self, quantity: Quantity) -> "StockQuantity":
        return StockQuantity(self.value + quantity.value)
