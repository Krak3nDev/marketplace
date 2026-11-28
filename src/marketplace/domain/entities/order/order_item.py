from dataclasses import dataclass

from marketplace.domain.exceptions import InvalidValue
from marketplace.domain.value_objects import Money

__all__ = ["OrderItem"]


@dataclass(kw_only=True)
class OrderItem:
    """One line of an order: a snapshot of the product's title and sale price at checkout."""

    product_id: int
    quantity: int
    price_at_purchase: Money
    title: str
    # seller profile of the product; None only on lines created before checkout read the catalog
    seller_id: int | None = None

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise InvalidValue("Quantity must be greater than zero")
        if self.price_at_purchase == Money.zero():
            raise InvalidValue("Price must be greater than zero")

    @property
    def line_total(self) -> Money:
        return self.price_at_purchase.times(self.quantity)
