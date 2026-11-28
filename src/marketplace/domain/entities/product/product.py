from dataclasses import dataclass, field

from marketplace.domain.entities.product.value_objects import ProductDescription, ProductName, StockQuantity
from marketplace.domain.exceptions import DomainError
from marketplace.domain.value_objects import DiscountPercent, Money, Quantity

__all__ = ["Product"]


@dataclass(kw_only=True)
class Product:
    """Every field is a validated value: a negative price, 150 % discount or empty name cannot exist."""

    id: int = field(init=False)
    name: ProductName
    description: ProductDescription | None
    price: Money
    discount: DiscountPercent
    stock_quantity: StockQuantity
    owner_id: int
    category_id: int
    is_active: bool = True

    @property
    def sale_price(self) -> Money:
        """Unit price a buyer pays: `price` minus `discount`, rounded half-up to cents."""
        return self.price.minus(self.discount)

    @property
    def is_purchasable(self) -> bool:
        return self.is_active and self.sale_price > Money.zero()

    def take_from_stock(self, quantity: Quantity) -> None:
        """Reserve units for an order; checkout calls it with the product row locked."""
        if not self.stock_quantity.covers(quantity):
            raise DomainError(f"Only {self.stock_quantity.value} of {self.name!s} left in stock.")
        self.stock_quantity = self.stock_quantity.minus(quantity)

    def return_to_stock(self, quantity: Quantity) -> None:
        self.stock_quantity = self.stock_quantity.plus(quantity)

    def archive(self) -> None:
        self.is_active = False
