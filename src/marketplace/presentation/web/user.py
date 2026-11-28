from dataclasses import dataclass
from http import HTTPStatus
from typing import assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from marketplace.application.user.register import EmailTaken, Registered, RegisterUserCommand, RegisterUserRequest
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.entities.user.value_objects import Password
from marketplace.domain.value_objects import Email, PersonName, Phone
from marketplace.presentation.web.problem import problem_response

user_router = APIRouter(prefix="/users", tags=["users"], route_class=DishkaRoute)


@dataclass(frozen=True, slots=True)
class RegisterBody:
    first_name: str
    last_name: str
    email: str
    password: str
    phone: str


@user_router.post("/", status_code=HTTPStatus.CREATED)
async def register_user(body: RegisterBody, command: FromDishka[RegisterUserCommand]) -> JSONResponse:
    outcome = await command.execute(
        request=RegisterUserRequest(
            first_name=PersonName(body.first_name),
            last_name=PersonName(body.last_name),
            email=Email(body.email),
            password=Password(body.password),
            phone=Phone(body.phone),
        )
    )
    match outcome:
        case Registered(user_id=user_id):
            return JSONResponse({"id": user_id}, status_code=HTTPStatus.CREATED)
        case EmailTaken():
            return problem_response(
                status=HTTPStatus.CONFLICT, code=ErrorCode.DOMAIN_EMAIL_TAKEN, detail="Email already exists"
            )
        case _:
            assert_never(outcome)


@user_router.get("/me")
async def me() -> dict[str, str]:
    return {"username": "me"}
