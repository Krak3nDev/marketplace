import re
from dataclasses import dataclass
from typing import Final

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue

__all__ = [
    "EMAIL_MAX_LENGTH",
    "NAME_MAX_LENGTH",
    "PHONE_MAX_LENGTH",
    "Email",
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
