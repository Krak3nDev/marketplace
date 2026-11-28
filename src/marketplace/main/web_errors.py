from fastapi import FastAPI
from fastapi.responses import ORJSONResponse
from starlette.requests import Request

from marketplace.application.common.payment_provider import PaymentNotificationRejected
from marketplace.domain.exceptions import (
    BaseNotFound,
    DomainError,
    InvalidValue,
    ValidationError,
)
from marketplace.infrastructure.exceptions import UnauthorizedError


async def business_logic_error_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=409, content={"detail": str(exception)})


async def resource_not_found(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=404, content={"detail": str(exception)})


async def validation_exception_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=400, content={"detail": str(exception)})


async def invalid_value_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=422, content={"detail": str(exception)})


async def unauthorized_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=401, content={"detail": str(exception)})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, business_logic_error_handler)
    app.add_exception_handler(BaseNotFound, resource_not_found)
    app.add_exception_handler(ValidationError, validation_exception_handler)
    app.add_exception_handler(InvalidValue, invalid_value_handler)
    app.add_exception_handler(PaymentNotificationRejected, unauthorized_handler)
    app.add_exception_handler(UnauthorizedError, unauthorized_handler)
