from http import HTTPStatus
from typing import Annotated, assert_never

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Header, Request, Response, status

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
from marketplace.common.error_codes import ErrorCode
from marketplace.presentation.web.problem import problem_response

payment_router = APIRouter(
    prefix="/payments",
    tags=["payments"],
    route_class=DishkaRoute,
)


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
            return problem_response(
                status=HTTPStatus.NOT_FOUND, code=ErrorCode.DOMAIN_ORDER_NOT_FOUND, detail=f"Order {order_id} not found"
            )
        case AmountMismatch(expected=expected, paid=paid):
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_PAYMENT_AMOUNT_MISMATCH,
                detail=f"Paid amount {paid} does not match order total {expected}",
            )
        case TransactionUsedElsewhere():
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_TRANSACTION_REUSED,
                detail="Transaction is already recorded for another order",
            )
        case OrderNotPayable(status=order_status):
            return problem_response(
                status=HTTPStatus.CONFLICT,
                code=ErrorCode.DOMAIN_ORDER_NOT_PAYABLE,
                detail=f"Order is not payable in status {order_status}",
            )
        case _:
            assert_never(outcome)
