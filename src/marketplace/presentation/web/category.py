from dataclasses import dataclass
from http import HTTPStatus
from typing import assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from marketplace.application.category.commands import (
    CategoryCreated,
    CategoryCycle,
    CategoryDeleted,
    CategoryInUse,
    CategoryUpdated,
    CreateCategoryCommand,
    CreateCategoryRequest,
    DeleteCategoryCommand,
    DeleteCategoryRequest,
    UpdateCategoryCommand,
    UpdateCategoryRequest,
)
from marketplace.application.category.outcomes import CategoryNotFound
from marketplace.application.category.queries import (
    CategoryView,
    GetCategoryQuery,
    GetCategoryRequest,
    ListCategoriesQuery,
)
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.entities.category.value_objects import CategoryName
from marketplace.presentation.web.problem import problem_response

category_router = APIRouter(prefix="/categories", tags=["categories"], route_class=DishkaRoute)


def _not_found(category_id: int) -> JSONResponse:
    return problem_response(
        status=HTTPStatus.NOT_FOUND,
        code=ErrorCode.DOMAIN_CATEGORY_NOT_FOUND,
        detail=f"Category {category_id} not found",
    )


@dataclass(frozen=True, slots=True)
class CreateCategoryBody:
    name: str
    parent_category_id: int | None = None


@category_router.post("/", status_code=HTTPStatus.CREATED)
async def create_category(body: CreateCategoryBody, command: FromDishka[CreateCategoryCommand]) -> JSONResponse:
    outcome = await command.execute(
        request=CreateCategoryRequest(name=CategoryName(body.name), parent_category_id=body.parent_category_id)
    )
    match outcome:
        case CategoryCreated(category_id=category_id):
            return JSONResponse({"id": category_id}, status_code=HTTPStatus.CREATED)
        case CategoryNotFound(category_id=missing):
            return _not_found(missing)
        case _:
            assert_never(outcome)


@category_router.get("/", status_code=HTTPStatus.OK)
async def list_categories(query: FromDishka[ListCategoriesQuery]) -> list[CategoryView]:
    return await query.execute()


@category_router.get("/{category_id}", status_code=HTTPStatus.OK, response_model=None)
async def get_category(category_id: int, query: FromDishka[GetCategoryQuery]) -> CategoryView | JSONResponse:
    category = await query.execute(request=GetCategoryRequest(category_id=category_id))
    return _not_found(category_id) if category is None else category


@dataclass(frozen=True, slots=True)
class UpdateCategoryBody:
    name: str | None = None
    parent_category_id: int | None = None
    make_root: bool = False


@category_router.patch("/{category_id}", status_code=HTTPStatus.NO_CONTENT)
async def update_category(
    category_id: int, body: UpdateCategoryBody, command: FromDishka[UpdateCategoryCommand]
) -> Response:
    outcome = await command.execute(
        request=UpdateCategoryRequest(
            category_id=category_id,
            name=None if body.name is None else CategoryName(body.name),
            parent_category_id=body.parent_category_id,
            make_root=body.make_root,
        )
    )
    match outcome:
        case CategoryUpdated():
            return Response(status_code=HTTPStatus.NO_CONTENT)
        case CategoryNotFound(category_id=missing):
            return _not_found(missing)
        case CategoryCycle(parent_category_id=parent_id):
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_CATEGORY_CYCLE,
                detail=f"Category {parent_id} is this category or one of its descendants",
            )
        case _:
            assert_never(outcome)


@category_router.delete("/{category_id}", status_code=HTTPStatus.NO_CONTENT)
async def delete_category(category_id: int, command: FromDishka[DeleteCategoryCommand]) -> Response:
    outcome = await command.execute(request=DeleteCategoryRequest(category_id=category_id))
    match outcome:
        case CategoryDeleted():
            return Response(status_code=HTTPStatus.NO_CONTENT)
        case CategoryNotFound():
            return _not_found(category_id)
        case CategoryInUse():
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_CATEGORY_IN_USE,
                detail="The category still has products or subcategories",
            )
        case _:
            assert_never(outcome)
