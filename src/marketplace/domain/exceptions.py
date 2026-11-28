"""Legacy exceptions with their original call signatures, now part of the AppException hierarchy.

They stay until every module returns typed outcomes instead (see common/exceptions.py);
new code raises common.exceptions directly or returns a sum type.
"""

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import DomainException, NotFoundException
from marketplace.common.exceptions import InvalidValue as CodedInvalidValue

__all__ = ["BaseNotFound", "DomainError", "EntityNotFound", "InvalidValue"]


class DomainError(DomainException):
    def __init__(self, message: str | None = None) -> None:
        super().__init__(code=ErrorCode.DOMAIN_RULE_VIOLATED, message=message or "Domain Error")


class BaseNotFound(NotFoundException):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(code=ErrorCode.DOMAIN_ENTITY_NOT_FOUND, message=message)


class EntityNotFound(BaseNotFound):
    def __init__(self, field_name: str, value: int) -> None:
        super().__init__(f"{field_name} with ID {value} not found")


class InvalidValue(CodedInvalidValue):
    def __init__(self, message: str) -> None:
        super().__init__(code=ErrorCode.DOMAIN_VALUE_INVALID, message=message)
