from typing import Annotated, assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Header, Request, Response, status
from fastapi.responses import ORJSONResponse

from marketplace.application.order.confirm_payment import (
    AmountMismatch,
    ConfirmPaymentCommand,
    ConfirmPaymentRequest,
    OrderNotPayable,
    PaymentAlreadyRecorded,
    PaymentRecorded,
    TransactionUsedElsewhere,
)
from marketplace.application.order.outcomes import OrderNotFound

payment_router = APIRouter(
    prefix="/payments",
    tags=["payments"],
    route_class=DishkaRoute,
)


def _detail(status_code: int, detail: str) -> Response:
    return ORJSONResponse(status_code=status_code, content={"detail": detail})


@payment_router.post("/webhook", status_code=status.HTTP_204_NO_CONTENT)
async def payment_webhook(
    request: Request,
    command: FromDishka[ConfirmPaymentCommand],
    x_payment_signature: Annotated[str | None, Header()] = None,
) -> Response:
    """Called by the payment provider, not by buyers: the signature is checked over the raw body.

    A 2xx tells the provider to stop retrying, so a repeated notification is acknowledged too.
    """
    outcome = await command.execute(
        request=ConfirmPaymentRequest(body=await request.body(), signature=x_payment_signature)
    )
    match outcome:
        case PaymentRecorded() | PaymentAlreadyRecorded():
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        case OrderNotFound(order_id=order_id):
            return _detail(status.HTTP_404_NOT_FOUND, f"order_id with ID {order_id} not found")
        case AmountMismatch(expected=expected, paid=paid):
            return _detail(status.HTTP_409_CONFLICT, f"Paid amount {paid} does not match order total {expected}")
        case TransactionUsedElsewhere():
            return _detail(status.HTTP_409_CONFLICT, "Transaction is already recorded for another order")
        case OrderNotPayable(status=order_status):
            return _detail(status.HTTP_409_CONFLICT, f"Order is not payable in status {order_status}")
        case _:
            assert_never(outcome)
