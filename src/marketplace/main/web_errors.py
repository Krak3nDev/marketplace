from fastapi import FastAPI
from fastapi.responses import ORJSONResponse
from starlette.requests import Request

from marketplace.domain.exceptions import (
    BaseNotFound,
    DomainError,
    InvalidValue,
    ValidationError,
)


async def business_logic_error_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=409, content={"detail": str(exception)})


async def resource_not_found(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=404, content={"detail": str(exception)})


async def validation_exception_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=400, content={"detail": str(exception)})


async def invalid_value_handler(request: Request, exception: Exception) -> ORJSONResponse:
    return ORJSONResponse(status_code=422, content={"detail": str(exception)})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, business_logic_error_handler)
    app.add_exception_handler(BaseNotFound, resource_not_found)
    app.add_exception_handler(ValidationError, validation_exception_handler)
    app.add_exception_handler(InvalidValue, invalid_value_handler)
