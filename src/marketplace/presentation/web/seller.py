from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated, assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from marketplace.application.seller.commands import (
    AlreadyASeller,
    OpenShopCommand,
    OpenShopRequest,
    SellerNotFound,
    ShopOpened,
    ShopUpdated,
    UpdateShopCommand,
    UpdateShopRequest,
)
from marketplace.application.seller.queries import (
    GetSellerQuery,
    GetSellerRequest,
    ListSellersQuery,
    ListSellersRequest,
    SellerView,
)
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.entities.seller.value_objects import ShopText, StoreName
from marketplace.presentation.web.problem import problem_response

seller_router = APIRouter(prefix="/sellers", tags=["sellers"], route_class=DishkaRoute)


def _not_found(seller_id: int) -> JSONResponse:
    return problem_response(
        status=HTTPStatus.NOT_FOUND, code=ErrorCode.DOMAIN_SELLER_NOT_FOUND, detail=f"Seller {seller_id} not found"
    )


@dataclass(frozen=True, slots=True)
class OpenShopBody:
    store_name: str
    contact_info: str
    return_policy: str
    delivery_terms: str


@seller_router.post("/", status_code=HTTPStatus.CREATED)
async def open_shop(body: OpenShopBody, command: FromDishka[OpenShopCommand]) -> JSONResponse:
    outcome = await command.execute(
        request=OpenShopRequest(
            store_name=StoreName(body.store_name),
            contact_info=ShopText(body.contact_info),
            return_policy=ShopText(body.return_policy),
            delivery_terms=ShopText(body.delivery_terms),
        )
    )
    match outcome:
        case ShopOpened(seller_id=seller_id):
            return JSONResponse({"id": seller_id}, status_code=HTTPStatus.CREATED)
        case AlreadyASeller(seller_id=seller_id):
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_ALREADY_A_SELLER,
                detail=f"You already have a shop ({seller_id})",
            )
        case _:
            assert_never(outcome)


@seller_router.get("/", status_code=HTTPStatus.OK)
async def list_sellers(
    query: FromDishka[ListSellersQuery],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[SellerView]:
    return await query.execute(request=ListSellersRequest(limit=limit, offset=offset))


@seller_router.get("/{seller_id}", status_code=HTTPStatus.OK, response_model=None)
async def get_seller(seller_id: int, query: FromDishka[GetSellerQuery]) -> SellerView | JSONResponse:
    seller = await query.execute(request=GetSellerRequest(seller_id=seller_id))
    return _not_found(seller_id) if seller is None else seller


@dataclass(frozen=True, slots=True)
class UpdateShopBody:
    store_name: str | None = None
    contact_info: str | None = None
    return_policy: str | None = None
    delivery_terms: str | None = None


@seller_router.patch("/{seller_id}", status_code=HTTPStatus.NO_CONTENT)
async def update_shop(seller_id: int, body: UpdateShopBody, command: FromDishka[UpdateShopCommand]) -> Response:
    outcome = await command.execute(
        request=UpdateShopRequest(
            seller_id=seller_id,
            store_name=None if body.store_name is None else StoreName(body.store_name),
            contact_info=None if body.contact_info is None else ShopText(body.contact_info),
            return_policy=None if body.return_policy is None else ShopText(body.return_policy),
            delivery_terms=None if body.delivery_terms is None else ShopText(body.delivery_terms),
        )
    )
    match outcome:
        case ShopUpdated():
            return Response(status_code=HTTPStatus.NO_CONTENT)
        case SellerNotFound():
            return _not_found(seller_id)
        case _:
            assert_never(outcome)
