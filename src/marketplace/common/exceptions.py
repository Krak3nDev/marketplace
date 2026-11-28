"""Exceptions are only for the global handler (main/web_errors.py).

Expected business outcomes (email taken, wrong password, order not payable, ...) are *returned*
as unions of frozen dataclasses and handled with `match` + `assert_never`; they are not raised.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from marketplace.common.error_codes import ErrorCode

__all__ = [
    "AccessDeniedException",
    "AppException",
    "ConflictException",
    "DomainException",
    "FieldError",
    "InfrastructureException",
    "InvalidValue",
    "NotFoundException",
    "UnauthenticatedException",
    "ValidationException",
]


@dataclass(frozen=True, kw_only=True)
class FieldError:
    field: str
    message: str
    code: str


@dataclass(kw_only=True, eq=False)
class AppException(Exception):
    code: ErrorCode
    message: str = ""
    details: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        super().__init__(self.message or self.code.value)

    def __str__(self) -> str:
        return self.message or self.code.value


@dataclass(kw_only=True, eq=False)
class InvalidValue(ValueError):
    """Raised by value objects in __post_init__: the input can never form a valid value (HTTP 422)."""

    code: ErrorCode
    message: str

    def __post_init__(self) -> None:
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message


@dataclass(kw_only=True, eq=False)
class DomainException(AppException):
    pass


@dataclass(kw_only=True, eq=False)
class NotFoundException(AppException):
    pass


@dataclass(kw_only=True, eq=False)
class ConflictException(AppException):
    pass


@dataclass(kw_only=True, eq=False)
class AccessDeniedException(AppException):
    pass


@dataclass(kw_only=True, eq=False)
class UnauthenticatedException(AppException):
    pass


@dataclass(kw_only=True, eq=False)
class ValidationException(AppException):
    errors: Sequence[FieldError] = ()


@dataclass(kw_only=True, eq=False)
class InfrastructureException(AppException):
    pass
