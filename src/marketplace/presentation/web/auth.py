from dataclasses import dataclass
from http import HTTPStatus
from typing import assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from marketplace.application.user.log_in import InvalidCredentials, LoggedIn, LogInCommand, LogInRequest
from marketplace.application.user.log_out import LoggedOut, LogOutCommand, LogOutRequest, NoSession
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.entities.user.value_objects import Password
from marketplace.domain.value_objects import Email
from marketplace.presentation.web.cookies import clear_session_cookie, read_session_cookie, set_session_cookie
from marketplace.presentation.web.problem import problem_response

auth_router = APIRouter(prefix="/auth", tags=["auth"], route_class=DishkaRoute)


@dataclass(frozen=True, slots=True)
class LogInBody:
    email: str
    password: str


@auth_router.post("/login", status_code=status.HTTP_200_OK)
async def login(body: LogInBody, request: Request, command: FromDishka[LogInCommand]) -> JSONResponse:
    outcome = await command.execute(
        request=LogInRequest(
            email=Email(body.email),
            password=Password(body.password),
            user_agent=request.headers.get("user-agent"),
            ip_address=request.client.host if request.client else None,
        )
    )
    match outcome:
        case LoggedIn(session_id=session_id, expires_at=expires_at):
            response = JSONResponse({"message": "You have successfully logged in."})
            set_session_cookie(response=response, session_id=session_id, expires_at=expires_at)
            return response
        case InvalidCredentials():
            return problem_response(
                status=HTTPStatus.UNAUTHORIZED,
                code=ErrorCode.APP_INVALID_CREDENTIALS,
                detail="Wrong email or password",
            )
        case _:
            assert_never(outcome)


@auth_router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(request: Request, command: FromDishka[LogOutCommand]) -> JSONResponse:
    outcome = await command.execute(request=LogOutRequest(session_id=read_session_cookie(request=request)))
    match outcome:
        case LoggedOut():
            response = JSONResponse({"message": "You have been logged out successfully."})
            clear_session_cookie(response=response)
            return response
        case NoSession():
            response = problem_response(
                status=HTTPStatus.UNAUTHORIZED, code=ErrorCode.APP_AUTH_REQUIRED, detail="Sign in to continue"
            )
            clear_session_cookie(response=response)
            return response
        case _:
            assert_never(outcome)
