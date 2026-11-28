"""Global exception handlers: every error leaves as application/problem+json."""

import logging
import traceback
from collections.abc import Mapping
from http import HTTPStatus
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import StatementError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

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
from marketplace.infrastructure.persistence.setup import describe_statement, is_database_unavailable
from marketplace.main.business_process import business_process_headers
from marketplace.presentation.web.problem import problem_response

__all__ = ["UnexpectedErrorMiddleware", "describe_failure", "register_exception_handlers", "status_for"]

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
        cause = exc.__cause__ or exc
        logger.error("infrastructure error %s on %s: %s", exc.code, request.url.path, describe_failure(cause))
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


def describe_failure(exc: BaseException) -> str:
    """One line about an unexpected error: its type and where it happened, never its message.

    A message can carry data (a database error repeats the offending value), so only types, the SQL verb and
    tables, or the innermost source line are logged; the full traceback is reproduced locally.
    """
    if isinstance(exc, StatementError):
        orig = type(exc.orig)
        cause = f" ({orig.__module__}.{orig.__qualname__})" if exc.orig is not None else ""
        operation = f" in db {describe_statement(exc.statement)}" if exc.statement else ""
        return f"{type(exc).__name__}{cause}{operation}"
    frames = traceback.extract_tb(exc.__traceback__)
    where = f" at {Path(frames[-1].filename).name}:{frames[-1].lineno} in {frames[-1].name}" if frames else ""
    return f"{type(exc).__name__}{where}"


def _unexpected_error_response(request: Request, exc: Exception, *, headers: Mapping[str, str]) -> JSONResponse:
    if is_database_unavailable(exc):  # the source failed, not this request: 503, the client may try again
        logger.error("database unavailable on %s %s: %s", request.method, request.url.path, describe_failure(exc))
        return problem_response(
            status=HTTPStatus.SERVICE_UNAVAILABLE,
            code=ErrorCode.INFRA_DATABASE_UNAVAILABLE,
            detail="The database is unavailable, try again later",
            headers=headers,
        )
    logger.error("unexpected error on %s %s: %s", request.method, request.url.path, describe_failure(exc))
    return problem_response(
        status=HTTPStatus.INTERNAL_SERVER_ERROR,
        code=ErrorCode.INFRA_SERVER_UNEXPECTED,
        detail="An unexpected error occurred",
        headers=headers,
    )


async def unexpected_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Starlette's last resort (ServerErrorMiddleware), outside the correlation middleware: sets the id header."""
    return _unexpected_error_response(request, exc, headers=business_process_headers())


class UnexpectedErrorMiddleware:
    """Answers whatever no other handler took with the same problem+json (500, or 503 when the database is
    unavailable), and does not re-raise it.

    Starlette's own catch-all (ServerErrorMiddleware) answers and then re-raises, so the server printed a second,
    multi-line traceback: the SQL text, and lines without the business-process id. Sits inside the
    correlation middleware, so the id is set and the 500 response gets its header like any other.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            response_started = response_started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            # inside the correlation middleware: it adds the business-process id header itself
            response = _unexpected_error_response(Request(scope), exc, headers={})
            if not response_started:  # otherwise the client already has its status; the error is logged
                await response(scope, receive, send)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(InvalidValue, invalid_value_handler)
    app.add_exception_handler(RequestValidationError, request_validation_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unexpected_exception_handler)
