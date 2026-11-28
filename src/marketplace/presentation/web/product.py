from dataclasses import dataclass
from decimal import Decimal
from http import HTTPStatus
from typing import Annotated, assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from marketplace.application.category.outcomes import CategoryNotFound
from marketplace.application.product.archive_product import (
    ArchiveProductCommand,
    ArchiveProductRequest,
    ProductArchived,
)
from marketplace.application.product.create_product import (
    CreateProductCommand,
    CreateProductRequest,
    ProductCreated,
)
from marketplace.application.product.outcomes import NotASeller, ProductNotFound
from marketplace.application.product.queries import (
    GetProductQuery,
    GetProductRequest,
    ListProductsQuery,
    ListProductsRequest,
    ProductView,
)
from marketplace.application.product.update_product import (
    ProductUpdated,
    UpdateProductCommand,
    UpdateProductRequest,
)
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.entities.product.value_objects import ProductDescription, ProductName, StockQuantity
from marketplace.domain.value_objects import DiscountPercent, Money
from marketplace.presentation.web.problem import problem_response

product_router = APIRouter(prefix="/products", tags=["products"], route_class=DishkaRoute)


def _product_not_found(product_id: int) -> JSONResponse:
    return problem_response(
        status=HTTPStatus.NOT_FOUND, code=ErrorCode.DOMAIN_PRODUCT_NOT_FOUND, detail=f"Product {product_id} not found"
    )


def _category_not_found(outcome: CategoryNotFound) -> JSONResponse:
    return problem_response(
        status=HTTPStatus.NOT_FOUND,
        code=ErrorCode.DOMAIN_CATEGORY_NOT_FOUND,
        detail=f"Category {outcome.category_id} not found",
    )


@dataclass(frozen=True, slots=True)
class CreateProductBody:
    name: str
    description: str | None
    price: Decimal
    discount: int
    stock_quantity: int
    category_id: int


@product_router.post("/", status_code=HTTPStatus.CREATED)
async def create_product(body: CreateProductBody, command: FromDishka[CreateProductCommand]) -> JSONResponse:
    outcome = await command.execute(
        request=CreateProductRequest(
            name=ProductName(body.name),
            description=None if body.description is None else ProductDescription(body.description),
            price=Money(body.price),
            discount=DiscountPercent(body.discount),
            stock_quantity=StockQuantity(body.stock_quantity),
            category_id=body.category_id,
        )
    )
    match outcome:
        case ProductCreated(product_id=product_id):
            return JSONResponse({"id": product_id}, status_code=HTTPStatus.CREATED)
        case NotASeller():
            return problem_response(
                status=HTTPStatus.FORBIDDEN, code=ErrorCode.APP_NOT_A_SELLER, detail="Only sellers list products"
            )
        case CategoryNotFound():
            return _category_not_found(outcome)
        case _:
            assert_never(outcome)


@product_router.get("/", status_code=HTTPStatus.OK)
async def list_products(
    query: FromDishka[ListProductsQuery],
    category_id: Annotated[int | None, Query()] = None,
    min_price: Annotated[Decimal | None, Query()] = None,
    max_price: Annotated[Decimal | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ProductView]:
    return await query.execute(
        request=ListProductsRequest(
            category_id=category_id,
            min_price=None if min_price is None else Money(min_price),
            max_price=None if max_price is None else Money(max_price),
            limit=limit,
            offset=offset,
        )
    )


@product_router.get("/{product_id}", status_code=HTTPStatus.OK, response_model=None)
async def get_product(product_id: int, query: FromDishka[GetProductQuery]) -> ProductView | JSONResponse:
    product = await query.execute(request=GetProductRequest(product_id=product_id))
    return _product_not_found(product_id) if product is None else product


@dataclass(frozen=True, slots=True)
class UpdateProductBody:
    name: str | None = None
    description: str | None = None
    price: Decimal | None = None
    discount: int | None = None
    stock_quantity: int | None = None
    category_id: int | None = None


@product_router.patch("/{product_id}", status_code=HTTPStatus.NO_CONTENT)
async def update_product(
    product_id: int, body: UpdateProductBody, command: FromDishka[UpdateProductCommand]
) -> Response:
    outcome = await command.execute(
        request=UpdateProductRequest(
            product_id=product_id,
            name=None if body.name is None else ProductName(body.name),
            description=None if body.description is None else ProductDescription(body.description),
            price=None if body.price is None else Money(body.price),
            discount=None if body.discount is None else DiscountPercent(body.discount),
            stock_quantity=None if body.stock_quantity is None else StockQuantity(body.stock_quantity),
            category_id=body.category_id,
        )
    )
    match outcome:
        case ProductUpdated():
            return Response(status_code=HTTPStatus.NO_CONTENT)
        case ProductNotFound():
            return _product_not_found(product_id)
        case CategoryNotFound():
            return _category_not_found(outcome)
        case _:
            assert_never(outcome)


@product_router.delete("/{product_id}", status_code=HTTPStatus.NO_CONTENT)
async def archive_product(product_id: int, command: FromDishka[ArchiveProductCommand]) -> Response:
    outcome = await command.execute(request=ArchiveProductRequest(product_id=product_id))
    match outcome:
        case ProductArchived():
            return Response(status_code=HTTPStatus.NO_CONTENT)
        case ProductNotFound():
            return _product_not_found(product_id)
        case _:
            assert_never(outcome)
