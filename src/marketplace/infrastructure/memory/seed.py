"""The static data the prototype starts with: two users (one with a shop), a category tree and three products."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Final

from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.category.value_objects import CategoryName
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.product.value_objects import ProductDescription, ProductName, StockQuantity
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.entities.seller.value_objects import ShopText, StoreName
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.user import User
from marketplace.domain.entities.user.value_objects import Password
from marketplace.domain.value_objects import DiscountPercent, Email, Money, PersonName, Phone
from marketplace.infrastructure.memory.store import MemoryStore

__all__ = ["SEED_PASSWORD", "SEED_USERS", "seeded_store"]

SEED_PASSWORD: Final = "supersecret"


@dataclass(frozen=True, kw_only=True)
class SeedUser:
    first_name: str
    last_name: str
    email: str


SEED_USERS: Final = (
    SeedUser(first_name="Olena", last_name="Seller", email="seller@example.com"),
    SeedUser(first_name="Ivan", last_name="Buyer", email="buyer@example.com"),
)


async def seeded_store(hasher: PasswordHasher) -> MemoryStore:
    store = MemoryStore()
    now = datetime.now(UTC)
    for seed in SEED_USERS:
        user = User(
            first_name=PersonName(seed.first_name),
            last_name=PersonName(seed.last_name),
            email=Email(seed.email),
            hashed_password=await hasher.hash(Password(SEED_PASSWORD)),
            phone=Phone("+380501112233"),
            registered_at=now,
        )
        user.id = store.next_id("users")
        store.users[user.id] = user

    shop = Seller(
        user_id=1,
        store_name=StoreName("Demo Store"),
        contact_info=ShopText("seller@example.com"),
        return_policy=ShopText("14 days"),
        delivery_terms=ShopText("Nova Poshta, 1-3 days"),
    )
    shop.id = store.next_id("sellers")
    store.sellers[shop.id] = shop

    for name, parent in (("Electronics", None), ("Phone accessories", 1), ("Books", None)):
        category = Category(name=CategoryName(name), parent_category_id=parent)
        category.id = store.next_id("categories")
        store.categories[category.id] = category

    for name, price, discount, stock, category_id in (
        ("USB-C cable", "9.99", 0, 100, 2),
        ("Phone case", "15.00", 10, 50, 2),
        ("Python book", "30.00", 0, 10, 3),
    ):
        product = Product(
            name=ProductName(name),
            description=ProductDescription(f"{name} (static seed data)"),
            price=Money(Decimal(price)),
            discount=DiscountPercent(discount),
            stock_quantity=StockQuantity(stock),
            owner_id=shop.id,
            category_id=category_id,
        )
        product.id = store.next_id("products")
        store.products[product.id] = product
    return store
