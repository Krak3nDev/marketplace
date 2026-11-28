from dataclasses import dataclass
from typing import Final

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue

__all__ = ["CATEGORY_NAME_MAX_LENGTH", "CategoryName"]

CATEGORY_NAME_MAX_LENGTH: Final = 30


@dataclass(frozen=True, slots=True)
class CategoryName:
    """Trimmed, 1-30 characters."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not 1 <= len(trimmed) <= CATEGORY_NAME_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_CATEGORY_NAME_INVALID,
                message=f"Category name must be 1-{CATEGORY_NAME_MAX_LENGTH} characters",
            )
        object.__setattr__(self, "value", trimmed)

    def __str__(self) -> str:
        return self.value
