from dataclasses import dataclass
from http import HTTPStatus
from typing import assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Response, status

from marketplace.application.order.cancel_order import (
    Cancelled,
    CancelOrderCommand,
    CancelOrderRequest,
    OrderNotCancellable,
)
from marketplace.application.order.checkout_order import (
    CheckoutOrderCommand,
    CheckoutOrderItem,
    CheckoutOrderRequest,
)
from marketplace.application.order.daily_revenue import (
    DailyRevenueQuery,
    DailyRevenueRequest,
    DailyRevenueView,
    ReportDays,
)
from marketplace.application.order.fulfill_order import (
    Fulfilled,
    FulfillOrderCommand,
    FulfillOrderRequest,
    OrderNotShippable,
)
from marketplace.application.order.list_my_orders import ListMyOrdersQuery, MyOrderView
from marketplace.application.order.order_status_stats import OrderStatusStatsQuery, OrderStatusStatsView
from marketplace.application.order.outcomes import OrderNotFound
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.value_objects import Quantity
from marketplace.presentation.web.problem import problem_response

order_router = APIRouter(
    prefix="/orders",
    tags=["orders"],
    route_class=DishkaRoute,
)


@dataclass(frozen=True, slots=True)
class CheckoutItemPayload:
    """Only what to buy; price and title are read from the catalog (extra fields are ignored)."""

    product_id: int
    quantity: int


@dataclass(frozen=True, slots=True)
class CreateOrderPayload:
    items: list[CheckoutItemPayload]


@order_router.post("/checkout", status_code=status.HTTP_201_CREATED)
async def checkout_order(
    payload: CreateOrderPayload,
    command: FromDishka[CheckoutOrderCommand],
) -> dict[str, int]:
    checked_out = await command.execute(
        request=CheckoutOrderRequest(
            items=[
                CheckoutOrderItem(
                    product_id=item.product_id,
                    quantity=Quantity(item.quantity),
                )
                for item in payload.items
            ]
        )
    )
    return {"id": checked_out.order_id}


def order_not_found(outcome: OrderNotFound) -> Response:
    return problem_response(
        status=HTTPStatus.NOT_FOUND, code=ErrorCode.DOMAIN_ORDER_NOT_FOUND, detail=f"Order {outcome.order_id} not found"
    )


@dataclass(frozen=True, slots=True)
class FulfillPayload:
    tracking_number: str | None = None


@order_router.post("/{order_id}/fulfill", status_code=status.HTTP_204_NO_CONTENT)
async def fulfill_order(
    order_id: int,
    payload: FulfillPayload,
    command: FromDishka[FulfillOrderCommand],
) -> Response:
    outcome = await command.execute(
        request=FulfillOrderRequest(
            order_id=order_id,
            tracking_number=payload.tracking_number,
        )
    )
    match outcome:
        case Fulfilled():
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        case OrderNotFound():
            return order_not_found(outcome)
        case OrderNotShippable(status=order_status):
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_ORDER_NOT_SHIPPABLE,
                detail=f"Only paid orders can be shipped; this one is {order_status.name}",
            )
        case _:
            assert_never(outcome)


@order_router.post("/{order_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_order(
    order_id: int,
    command: FromDishka[CancelOrderCommand],
) -> Response:
    outcome = await command.execute(request=CancelOrderRequest(order_id=order_id))
    match outcome:
        case Cancelled():
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        case OrderNotFound():
            return order_not_found(outcome)
        case OrderNotCancellable(status=order_status):
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_ORDER_NOT_CANCELLABLE,
                detail=f"A {order_status.name} order cannot be cancelled",
            )
        case _:
            assert_never(outcome)


@order_router.get("/me", status_code=status.HTTP_200_OK)
async def my_orders(
    query: FromDishka[ListMyOrdersQuery],
) -> list[MyOrderView]:
    return await query.execute()


@order_router.get("/stats/statuses", status_code=status.HTTP_200_OK)
async def status_stats(
    query: FromDishka[OrderStatusStatsQuery],
) -> OrderStatusStatsView:
    return await query.execute()


@order_router.get("/stats/daily-revenue", status_code=status.HTTP_200_OK)
async def daily_revenue(
    query: FromDishka[DailyRevenueQuery],
    days: int = 30,
) -> list[DailyRevenueView]:
    return await query.execute(request=DailyRevenueRequest(days=ReportDays(days)))
