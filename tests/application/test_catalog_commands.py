"""Category and product commands against in-memory ports: the exact outcome of every case, and what is stored.

Written after mutation testing: `CategoryUpdated(category_id=None)`, `ProductArchived(product_id=None)` and the
like survived, because the HTTP layer answers with the id from the path and no test read the outcome itself.
The outcome is the command's contract, so it is checked here, where nothing else stands in front of it.
"""

from collections.abc import Collection
from dataclasses import dataclass, field
from decimal import Decimal

import pytest

from marketplace.application.category.commands import (
    CategoryCycle,
    CategoryDeleted,
    CategoryInUse,
    CategoryUpdated,
    DeleteCategoryCommand,
    DeleteCategoryRequest,
    UpdateCategoryCommand,
    UpdateCategoryRequest,
)
from marketplace.application.category.outcomes import CategoryNotFound
from marketplace.application.product.archive_product import (
    ArchiveProductCommand,
    ArchiveProductRequest,
    ProductArchived,
)
from marketplace.application.product.outcomes import ProductNotFound
from marketplace.application.product.update_product import ProductUpdated, UpdateProductCommand, UpdateProductRequest
from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.category.value_objects import CategoryName
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.product.value_objects import ProductName, StockQuantity
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.entities.seller.value_objects import ShopText, StoreName
from marketplace.domain.value_objects import DiscountPercent, Money

OWNER_USER, OWNER_SELLER, RIVAL_USER, RIVAL_SELLER, SHOPLESS_USER = 1, 10, 2, 20, 3
MISSING = 999


@dataclass(frozen=True)
class FixedUser:
    user_id: int

    async def get_current_user_id(self) -> int:
        return self.user_id


class FakeTransactionManager:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self) -> None:
        return None


def _category(category_id: int, parent_id: int | None = None) -> Category:
    category = Category(name=CategoryName(f"Category {category_id}"), parent_category_id=parent_id)
    category.id = category_id
    return category


@dataclass
class FakeCategories:
    """A tree 1 <- 2 <- 3 (3 is a grandchild of 1) and a separate root 4; `in_use` lists ids with dependants."""

    rows: dict[int, Category] = field(
        default_factory=lambda: {1: _category(1), 2: _category(2, 1), 3: _category(3, 2), 4: _category(4)}
    )
    in_use: set[int] = field(default_factory=set)
    removed: list[int] = field(default_factory=list)

    async def by_id(self, category_id: int) -> Category | None:
        return self.rows.get(category_id)

    async def ancestor_ids(self, category_id: int) -> list[int]:
        ancestors: list[int] = []
        parent = self.rows[category_id].parent_category_id
        while parent is not None:
            ancestors.append(parent)
            parent = self.rows[parent].parent_category_id
        return ancestors

    async def is_in_use(self, category_id: int) -> bool:
        return category_id in self.in_use

    def add(self, category: Category) -> None:
        raise AssertionError("not used")

    async def remove(self, category: Category) -> None:
        self.removed.append(category.id)
        del self.rows[category.id]


def _seller(user_id: int, seller_id: int) -> Seller:
    text = ShopText("-")
    seller = Seller(
        user_id=user_id, store_name=StoreName("S"), contact_info=text, return_policy=text, delivery_terms=text
    )
    seller.id = seller_id
    return seller


class FakeSellers:
    _by_user = {OWNER_USER: _seller(OWNER_USER, OWNER_SELLER), RIVAL_USER: _seller(RIVAL_USER, RIVAL_SELLER)}

    async def by_id(self, seller_id: int) -> Seller | None:
        raise AssertionError("not used")

    async def by_user_id(self, user_id: int) -> Seller | None:
        return self._by_user.get(user_id)

    def add(self, seller: Seller) -> None:
        raise AssertionError("not used")


def _product(product_id: int = 7) -> Product:
    product = Product(
        name=ProductName("Kettle"),
        description=None,
        price=Money(Decimal("10.00")),
        discount=DiscountPercent(0),
        stock_quantity=StockQuantity(5),
        owner_id=OWNER_SELLER,
        category_id=1,
    )
    product.id = product_id
    return product


@dataclass
class FakeProducts:
    rows: dict[int, Product] = field(default_factory=lambda: {7: _product(7)})

    async def by_id(self, product_id: int) -> Product | None:
        return self.rows.get(product_id)

    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        raise AssertionError("not used")

    def add(self, product: Product) -> None:
        raise AssertionError("not used")

    async def remove(self, product: Product) -> None:
        raise AssertionError("not used")


async def _update_category(
    categories: FakeCategories,
    category_id: int,
    *,
    parent: int | None = None,
    name: str | None = None,
    make_root: bool = False,
) -> tuple[object, int]:
    tm = FakeTransactionManager()
    command = UpdateCategoryCommand(categories=categories, transaction_manager=tm, id_provider=FixedUser(OWNER_USER))
    request = UpdateCategoryRequest(
        category_id=category_id,
        name=CategoryName(name) if name is not None else None,
        parent_category_id=parent,
        make_root=make_root,
    )
    return await command.execute(request=request), tm.commits


@pytest.mark.asyncio
async def test_moving_and_renaming_a_category_is_stored_and_reported_by_its_id() -> None:
    categories = FakeCategories()
    assert await _update_category(categories, 3, parent=4, name="Moved") == (CategoryUpdated(category_id=3), 1)
    assert (categories.rows[3].parent_category_id, categories.rows[3].name) == (4, CategoryName("Moved"))
    assert await _update_category(categories, 3, make_root=True) == (CategoryUpdated(category_id=3), 1)
    assert categories.rows[3].parent_category_id is None


@pytest.mark.asyncio
async def test_a_category_update_names_what_is_missing_or_would_form_a_cycle() -> None:
    categories = FakeCategories()
    assert await _update_category(categories, MISSING, name="X") == (CategoryNotFound(category_id=MISSING), 0)
    assert await _update_category(categories, 2, parent=MISSING) == (CategoryNotFound(category_id=MISSING), 0)
    assert await _update_category(categories, 1, parent=3) == (CategoryCycle(category_id=1, parent_category_id=3), 0)
    assert await _update_category(categories, 2, parent=2) == (CategoryCycle(category_id=2, parent_category_id=2), 0)
    assert categories.rows[1].parent_category_id is None and categories.rows[2].parent_category_id == 1


async def _delete_category(categories: FakeCategories, category_id: int) -> tuple[object, int]:
    tm = FakeTransactionManager()
    command = DeleteCategoryCommand(categories=categories, transaction_manager=tm, id_provider=FixedUser(OWNER_USER))
    return await command.execute(request=DeleteCategoryRequest(category_id=category_id)), tm.commits


@pytest.mark.asyncio
async def test_deleting_a_category_reports_each_outcome_by_id() -> None:
    categories = FakeCategories(in_use={1})
    assert await _delete_category(categories, MISSING) == (CategoryNotFound(category_id=MISSING), 0)
    assert await _delete_category(categories, 1) == (CategoryInUse(category_id=1), 0)
    assert await _delete_category(categories, 4) == (CategoryDeleted(category_id=4), 1)
    assert categories.removed == [4]


async def _archive(products: FakeProducts, user_id: int, product_id: int = 7) -> tuple[object, int]:
    tm = FakeTransactionManager()
    command = ArchiveProductCommand(
        products=products, sellers=FakeSellers(), transaction_manager=tm, id_provider=FixedUser(user_id)
    )
    return await command.execute(request=ArchiveProductRequest(product_id=product_id)), tm.commits


@pytest.mark.asyncio
async def test_only_the_owner_archives_a_product_and_the_outcome_names_it() -> None:
    products = FakeProducts()
    for user_id, product_id in ((OWNER_USER, MISSING), (RIVAL_USER, 7), (SHOPLESS_USER, 7)):
        assert await _archive(products, user_id, product_id) == (ProductNotFound(product_id=product_id), 0)
    assert products.rows[7].is_active
    assert await _archive(products, OWNER_USER) == (ProductArchived(product_id=7), 1)
    assert not products.rows[7].is_active


async def _update_product(
    products: FakeProducts, user_id: int, *, product_id: int = 7, category_id: int | None = None
) -> tuple[object, int]:
    tm = FakeTransactionManager()
    command = UpdateProductCommand(
        products=products,
        sellers=FakeSellers(),
        categories=FakeCategories(),
        transaction_manager=tm,
        id_provider=FixedUser(user_id),
    )
    request = UpdateProductRequest(
        product_id=product_id,
        name=None,
        description=None,
        price=Money(Decimal("12.00")),
        discount=None,
        stock_quantity=None,
        category_id=category_id,
    )
    return await command.execute(request=request), tm.commits


@pytest.mark.asyncio
async def test_a_product_update_reports_each_outcome_by_id() -> None:
    products = FakeProducts()
    for user_id, product_id in ((OWNER_USER, MISSING), (RIVAL_USER, 7), (SHOPLESS_USER, 7)):
        assert await _update_product(products, user_id, product_id=product_id) == (
            ProductNotFound(product_id=product_id),
            0,
        )
    assert await _update_product(products, OWNER_USER, category_id=MISSING) == (
        CategoryNotFound(category_id=MISSING),
        0,
    )
    assert products.rows[7].price == Money(Decimal("10.00"))
    assert await _update_product(products, OWNER_USER, category_id=4) == (ProductUpdated(product_id=7), 1)
    assert (products.rows[7].price, products.rows[7].category_id) == (Money(Decimal("12.00")), 4)
