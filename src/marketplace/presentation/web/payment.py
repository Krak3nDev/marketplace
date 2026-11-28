from typing import Annotated

from dishka import FromDishka
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Header, Request, status

from marketplace.application.order.confirm_payment import (
    ConfirmPaymentCommand,
    ConfirmPaymentRequest,
)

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
) -> None:
    """Called by the payment provider, not by buyers: the signature is checked over the raw body."""
    await command.execute(ConfirmPaymentRequest(body=await request.body(), signature=x_payment_signature))
