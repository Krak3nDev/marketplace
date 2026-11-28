from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from marketplace.domain.exceptions import DomainError


@dataclass
class Product:
    id: int = field(init=False)
    name: str
    description: str | None
    price: Decimal
    discount: int
    stock_quantity: int
    owner_id: int
    category_id: int
    is_active: bool = True

    def change_name(self, name: str) -> None:
        if not name:
            raise DomainError("Product name cannot be empty.")
        self.name = name

    def change_description(self, description: str | None) -> None:
        self.description = description

    def change_price(self, price: Decimal) -> None:
        if price < 0:
            raise DomainError("Price cannot be negative.")
        self.price = price

    def change_discount(self, discount: int) -> None:
        if not (0 <= discount <= 100):
            raise DomainError("Discount must be between 0 and 100.")
        self.discount = discount

    def change_stock_quantity(self, quantity: int) -> None:
        if quantity < 0:
            raise DomainError("Stock quantity cannot be negative.")
        self.stock_quantity = quantity

    def change_category(self, category_id: int) -> None:
        self.category_id = category_id

    @property
    def sale_price(self) -> Decimal:
        """Unit price a buyer pays: `price` minus `discount` percent, rounded half-up to cents."""
        discounted = Decimal(self.price) * (100 - self.discount) / 100
        return discounted.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def is_purchasable(self) -> bool:
        return self.is_active and self.sale_price > 0

    def take_from_stock(self, quantity: int) -> None:
        """Reserve units for an order; checkout calls it with the product row locked."""
        if quantity <= 0:
            raise DomainError("Quantity must be greater than zero.")
        if quantity > self.stock_quantity:
            raise DomainError(f"Product {self.id}: only {self.stock_quantity} left in stock.")
        self.stock_quantity -= quantity

    def return_to_stock(self, quantity: int) -> None:
        if quantity <= 0:
            raise DomainError("Quantity must be greater than zero.")
        self.stock_quantity += quantity

    def deactivate(self) -> None:
        self.is_active = False

    def activate(self) -> None:
        self.is_active = True
