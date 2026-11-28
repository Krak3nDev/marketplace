import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue

__all__ = [
    "EMAIL_MAX_LENGTH",
    "NAME_MAX_LENGTH",
    "PHONE_MAX_LENGTH",
    "MONEY_MAX",
    "QUANTITY_MAX",
    "DiscountPercent",
    "Email",
    "Money",
    "Quantity",
    "PersonName",
    "Phone",
]

EMAIL_MAX_LENGTH: Final = 320
EMAIL_PATTERN: Final = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

NAME_MAX_LENGTH: Final = 30

PHONE_MAX_LENGTH: Final = 20
PHONE_PATTERN: Final = re.compile(r"^\+?[0-9]{8,20}$")


@dataclass(frozen=True, slots=True)
class Email:
    """Trimmed address with a lowercased domain, at most 320 characters."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if len(trimmed) > EMAIL_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_EMAIL_INVALID, message=f"Email must be at most {EMAIL_MAX_LENGTH} characters"
            )
        if not EMAIL_PATTERN.match(trimmed):
            raise InvalidValue(code=ErrorCode.DOMAIN_EMAIL_INVALID, message="Email must look like name@domain.tld")
        local, domain = trimmed.rsplit("@", 1)
        object.__setattr__(self, "value", f"{local}@{domain.lower()}")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class PersonName:
    """First or last name: trimmed, 1-30 characters."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not trimmed:
            raise InvalidValue(code=ErrorCode.DOMAIN_NAME_INVALID, message="Name must not be empty")
        if len(trimmed) > NAME_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_NAME_INVALID, message=f"Name must be at most {NAME_MAX_LENGTH} characters"
            )
        object.__setattr__(self, "value", trimmed)

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class Phone:
    """8-20 digits with an optional leading +."""

    value: str

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not PHONE_PATTERN.match(trimmed):
            raise InvalidValue(
                code=ErrorCode.DOMAIN_PHONE_INVALID, message="Phone must contain 8-20 digits; optional leading +"
            )
        object.__setattr__(self, "value", trimmed)

    def __str__(self) -> str:
        return self.value


QUANTITY_MAX: Final = 2_147_483_647  # what an Integer column holds


@dataclass(frozen=True, slots=True, order=True)
class Quantity:
    """How many units: at least one."""

    value: int

    def __post_init__(self) -> None:
        if not 1 <= self.value <= QUANTITY_MAX:
            raise InvalidValue(code=ErrorCode.DOMAIN_QUANTITY_INVALID, message=f"Quantity must be 1-{QUANTITY_MAX}")

    def __add__(self, other: "Quantity") -> "Quantity":
        return Quantity(self.value + other.value)

    def __str__(self) -> str:
        return str(self.value)


@dataclass(frozen=True, slots=True)
class DiscountPercent:
    """A price discount in whole percent: 0-100."""

    value: int

    def __post_init__(self) -> None:
        if not 0 <= self.value <= 100:
            raise InvalidValue(code=ErrorCode.DOMAIN_DISCOUNT_INVALID, message="Discount must be 0-100 percent")

    def __str__(self) -> str:
        return f"{self.value}%"


CENT: Final = Decimal("0.01")
MONEY_MAX: Final = Decimal("99999999.99")  # what a Numeric(10, 2) column holds


@dataclass(frozen=True, slots=True, order=True)
class Money:
    """A non-negative amount in whole cents that fits Numeric(10, 2). No rounding happens implicitly."""

    amount: Decimal

    def __post_init__(self) -> None:
        if not self.amount.is_finite() or not 0 <= self.amount <= MONEY_MAX:
            raise InvalidValue(code=ErrorCode.DOMAIN_MONEY_INVALID, message=f"Amount must be 0-{MONEY_MAX}")
        if self.amount != self.amount.quantize(CENT):
            raise InvalidValue(code=ErrorCode.DOMAIN_MONEY_INVALID, message="Amount must be in whole cents")
        object.__setattr__(self, "amount", self.amount.quantize(CENT))  # 9.9 -> 9.90

    @classmethod
    def zero(cls) -> "Money":
        return cls(Decimal(0))

    def __add__(self, other: "Money") -> "Money":
        return Money(self.amount + other.amount)

    def times(self, quantity: Quantity) -> "Money":
        return Money(self.amount * quantity.value)

    def minus(self, discount: DiscountPercent) -> "Money":
        """Price after a discount; the only place money is rounded (half-up to cents)."""
        return Money((self.amount * (100 - discount.value) / 100).quantize(CENT, rounding=ROUND_HALF_UP))

    def __str__(self) -> str:
        return str(self.amount)
