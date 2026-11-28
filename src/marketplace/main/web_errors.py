"""Global exception handlers: every error leaves as application/problem+json."""

import logging
from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import (
    AccessDeniedException,
    AppException,
    ConflictException,
    DomainException,
    FieldError,
    InfrastructureException,
    InvalidValue,
    NotFoundException,
    UnauthenticatedException,
    ValidationException,
)
from marketplace.presentation.web.problem import problem_response

__all__ = ["register_exception_handlers", "status_for"]

logger = logging.getLogger(__name__)

STATUS_BY_EXCEPTION: Mapping[type[AppException], HTTPStatus] = {
    UnauthenticatedException: HTTPStatus.UNAUTHORIZED,
    AccessDeniedException: HTTPStatus.FORBIDDEN,
    NotFoundException: HTTPStatus.NOT_FOUND,
    ConflictException: HTTPStatus.CONFLICT,
    ValidationException: HTTPStatus.UNPROCESSABLE_ENTITY,
    DomainException: HTTPStatus.CONFLICT,
    InfrastructureException: HTTPStatus.BAD_GATEWAY,
}


def status_for(*, exc: AppException) -> HTTPStatus:
    for cls in type(exc).__mro__:
        if cls in STATUS_BY_EXCEPTION:
            return STATUS_BY_EXCEPTION[cls]
    return HTTPStatus.BAD_REQUEST


async def app_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppException)
    status = status_for(exc=exc)
    errors = exc.errors if isinstance(exc, ValidationException) else ()
    detail, details = exc.message or status.phrase, exc.details
    if isinstance(exc, InfrastructureException):
        logger.error("infrastructure error %s on %s", exc.code, request.url.path, exc_info=exc)
        detail, details = status.phrase, {}
    return problem_response(status=status, code=exc.code, detail=detail, errors=errors, details=details)


async def invalid_value_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, InvalidValue)
    return problem_response(status=HTTPStatus.UNPROCESSABLE_ENTITY, code=exc.code, detail=exc.message)


async def request_validation_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    errors = [_field_error(error=error) for error in exc.errors()]
    return problem_response(
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        code=ErrorCode.APP_REQUEST_INVALID,
        detail="Request validation failed",
        errors=errors,
    )


def _field_error(*, error: Mapping[str, object]) -> FieldError:
    location = error.get("loc", ())
    parts = [str(part) for part in location[1:]] if isinstance(location, tuple | list) else []
    return FieldError(
        field=".".join(parts) or "request",
        message=str(error.get("msg", "Invalid value")),
        code=str(error.get("type", "invalid")),
    )


async def http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    status = HTTPStatus(exc.status_code)
    code = ErrorCode.APP_ROUTE_NOT_FOUND if status is HTTPStatus.NOT_FOUND else ErrorCode.APP_REQUEST_REJECTED
    return problem_response(status=status, code=code, detail=str(exc.detail), headers=exc.headers)


async def unexpected_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unexpected error on %s %s", request.method, request.url.path, exc_info=exc)
    return problem_response(
        status=HTTPStatus.INTERNAL_SERVER_ERROR,
        code=ErrorCode.INFRA_SERVER_UNEXPECTED,
        detail="An unexpected error occurred",
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(InvalidValue, invalid_value_handler)
    app.add_exception_handler(RequestValidationError, request_validation_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unexpected_exception_handler)
