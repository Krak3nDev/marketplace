from decimal import Decimal

import pytest

from marketplace.domain.entities.product.product import Product
from marketplace.domain.exceptions import DomainError
from marketplace.domain.value_objects import Money


def make_product(*, price: str = "10.00", discount: int = 0, stock: int = 5, active: bool = True) -> Product:
    return Product(
        name="P",
        description=None,
        price=Decimal(price),
        discount=discount,
        stock_quantity=stock,
        owner_id=1,
        category_id=1,
        is_active=active,
    )


@pytest.mark.parametrize(
    ("price", "discount", "expected"),
    [("10.00", 0, "10.00"), ("50.00", 20, "40.00"), ("9.99", 15, "8.49"), ("0.05", 50, "0.03"), ("5.00", 100, "0.00")],
)
def test_sale_price_applies_percent_discount_rounded_half_up(price: str, discount: int, expected: str) -> None:
    assert make_product(price=price, discount=discount).sale_price == Money(Decimal(expected))


def test_only_active_products_with_a_price_are_purchasable() -> None:
    assert make_product().is_purchasable
    assert not make_product(active=False).is_purchasable
    assert not make_product(discount=100).is_purchasable
    assert not make_product(price="0.00").is_purchasable


def test_take_from_stock_never_goes_below_zero() -> None:
    product = make_product(stock=3)
    product.take_from_stock(3)
    assert product.stock_quantity == 0
    with pytest.raises(DomainError):
        product.take_from_stock(1)
    product.return_to_stock(2)
    assert product.stock_quantity == 2
