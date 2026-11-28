"""RFC 7807 problem+json responses (no pydantic: a TypedDict body)."""

from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import Final, TypedDict

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import FieldError

__all__ = ["PROBLEM_JSON", "Problem", "ProblemFieldError", "problem_response"]

PROBLEM_JSON: Final = "application/problem+json"


class ProblemFieldError(TypedDict):
    field: str
    message: str
    code: str


class Problem(TypedDict):
    type: str
    title: str
    status: int
    detail: str
    code: str
    errors: list[ProblemFieldError]
    details: dict[str, object]


def problem_response(
    *,
    status: HTTPStatus,
    code: ErrorCode,
    detail: str,
    errors: Sequence[FieldError] = (),
    headers: Mapping[str, str] | None = None,
    details: Mapping[str, object] | None = None,
) -> JSONResponse:
    encoded_details: dict[str, object] = jsonable_encoder(dict(details or {}))
    body: Problem = {
        "type": f"urn:marketplace:error:{code.lower().replace('_', '-')}",
        "title": status.phrase,
        "status": status.value,
        "detail": detail,
        "code": code,
        "errors": [{"field": e.field, "message": e.message, "code": e.code} for e in errors],
        "details": encoded_details,
    }
    return JSONResponse(status_code=status.value, content=body, media_type=PROBLEM_JSON, headers=dict(headers or {}))
