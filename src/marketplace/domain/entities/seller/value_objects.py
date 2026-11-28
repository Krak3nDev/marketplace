from dataclasses import dataclass
from typing import Final

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue

__all__ = ["SHOP_TEXT_MAX_LENGTH", "STORE_NAME_MAX_LENGTH", "ShopText", "StoreName"]

STORE_NAME_MAX_LENGTH: Final = 255
SHOP_TEXT_MAX_LENGTH: Final = 5_000


@dataclass(frozen=True, slots=True)
class StoreName:
    """Trimmed, 1-255 characters."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not 1 <= len(trimmed) <= STORE_NAME_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_STORE_NAME_INVALID,
                message=f"Store name must be 1-{STORE_NAME_MAX_LENGTH} characters",
            )
        object.__setattr__(self, "value", trimmed)


@dataclass(frozen=True, slots=True)
class ShopText:
    """Contact info, return policy or delivery terms: trimmed, 1-5 000 characters."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not 1 <= len(trimmed) <= SHOP_TEXT_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_SHOP_TEXT_INVALID,
                message=f"Shop details must be 1-{SHOP_TEXT_MAX_LENGTH} characters",
            )
        object.__setattr__(self, "value", trimmed)
