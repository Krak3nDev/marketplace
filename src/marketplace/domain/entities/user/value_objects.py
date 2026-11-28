from dataclasses import dataclass
from typing import Final

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue

__all__ = ["PASSWORD_MAX_LENGTH", "PASSWORD_MIN_LENGTH", "Password", "PasswordHash"]

PASSWORD_MIN_LENGTH: Final = 8
PASSWORD_MAX_LENGTH: Final = 128


@dataclass(frozen=True, slots=True)
class Password:
    """Plain-text password as typed (not stripped): 8-128 characters. Never stored, only hashed."""

    value: str

    def __post_init__(self) -> None:
        if not PASSWORD_MIN_LENGTH <= len(self.value) <= PASSWORD_MAX_LENGTH:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_PASSWORD_INVALID,
                message=f"Password must be {PASSWORD_MIN_LENGTH}-{PASSWORD_MAX_LENGTH} characters",
            )

    def __repr__(self) -> str:
        return "Password(***)"


@dataclass(frozen=True, slots=True)
class PasswordHash:
    """A stored password hash; a separate type so a plain password can never be stored or compared as one."""

    value: str

    def __post_init__(self) -> None:
        if not self.value:
            raise InvalidValue(code=ErrorCode.DOMAIN_PASSWORD_INVALID, message="Password hash must not be empty")

    def __repr__(self) -> str:
        return "PasswordHash(***)"
