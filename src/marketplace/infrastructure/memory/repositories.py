"""In-memory implementations of every repository port and of the TransactionManager (the static-data prototype)."""

from collections.abc import Collection

from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.domain.entities.order.order import AnyOrder, FulfilledOrder, PaidOrder, PendingPaymentOrder
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.entities.session import Session
from marketplace.domain.entities.session_repository import SessionRepository
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.domain.entities.user.user import User
from marketplace.domain.value_objects import Email
from marketplace.infrastructure.memory.store import MemoryUnitOfWork

__all__ = [
    "MemoryCategoryRepository",
    "MemoryOrderRepository",
    "MemoryProductRepository",
    "MemorySellerRepository",
    "MemorySessionRepository",
    "MemoryTransactionManager",
    "MemoryUserRepository",
]


class MemoryTransactionManager(TransactionManager):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def commit(self) -> None:
        self._unit_of_work.commit()

    async def flush(self) -> None:
        """Nothing to send: ids are given out by `add()` already."""


class MemoryUserRepository(UserRepository):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._rows = unit_of_work.users
        self._store = unit_of_work.store

    async def by_id(self, user_id: int) -> User | None:
        return self._rows.get(user_id)

    async def by_email(self, email: Email) -> User | None:
        return next(iter(self._rows.find(lambda user: user.email == email)), None)

    async def is_email_unique(self, email: Email) -> bool:
        return await self.by_email(email) is None

    def add(self, user: User) -> None:
        user.id = self._store.next_id("users")
        self._rows.put(user.id, user)


class MemorySessionRepository(SessionRepository):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._rows = unit_of_work.sessions

    async def by_id(self, session_id: str) -> Session | None:
        return self._rows.get(session_id)

    def add(self, session: Session) -> None:
        self._rows.put(session.session_id, session)

    async def save_expiry(self, session: Session) -> None:
        # its own "transaction", like the SQL repository: stored now, whether or not the request commits
        self._rows.write_now(session.session_id)


class MemorySellerRepository(SellerRepository):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._rows = unit_of_work.sellers
        self._store = unit_of_work.store

    async def by_id(self, seller_id: int) -> Seller | None:
        return self._rows.get(seller_id)

    async def by_user_id(self, user_id: int) -> Seller | None:
        return next(iter(self._rows.find(lambda seller: seller.user_id == user_id)), None)

    def add(self, seller: Seller) -> None:
        seller.id = self._store.next_id("sellers")
        self._rows.put(seller.id, seller)


class MemoryCategoryRepository(CategoryRepository):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._rows = unit_of_work.categories
        self._products = unit_of_work.products
        self._store = unit_of_work.store

    async def by_id(self, category_id: int) -> Category | None:
        return self._rows.get(category_id)

    async def ancestor_ids(self, category_id: int) -> list[int]:
        ancestors: list[int] = []
        current = self._rows.get(category_id)
        while current is not None and current.parent_category_id is not None:
            if current.parent_category_id in ancestors:
                break
            ancestors.append(current.parent_category_id)
            current = self._rows.get(current.parent_category_id)
        return ancestors

    async def is_in_use(self, category_id: int) -> bool:
        has_products = self._products.find(lambda product: product.category_id == category_id)
        has_children = self._rows.find(lambda category: category.parent_category_id == category_id)
        return bool(has_products or has_children)

    def add(self, category: Category) -> None:
        category.id = self._store.next_id("categories")
        self._rows.put(category.id, category)

    async def remove(self, category: Category) -> None:
        self._rows.remove(category.id)


class MemoryProductRepository(ProductRepository):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._unit_of_work = unit_of_work
        self._rows = unit_of_work.products
        self._store = unit_of_work.store

    async def by_id(self, product_id: int) -> Product | None:
        return self._rows.get(product_id)

    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        await self._unit_of_work.lock()
        found = (self._rows.get(product_id, fresh=True) for product_id in sorted(set(product_ids)))
        return [product for product in found if product is not None]

    def add(self, product: Product) -> None:
        product.id = self._store.next_id("products")
        self._rows.put(product.id, product)

    async def remove(self, product: Product) -> None:
        self._rows.remove(product.id)


class MemoryOrderRepository(OrderRepository):
    def __init__(self, unit_of_work: MemoryUnitOfWork) -> None:
        self._unit_of_work = unit_of_work
        self._rows = unit_of_work.orders
        self._store = unit_of_work.store

    async def by_id(self, order_id: int, *, for_update: bool = False) -> AnyOrder | None:
        if for_update:
            await self._unit_of_work.lock()
        return self._rows.get(order_id, fresh=for_update)

    async def by_transaction_id(self, transaction_id: str) -> AnyOrder | None:
        paid = self._rows.find(
            lambda order: isinstance(order, PaidOrder | FulfilledOrder) and order.transaction_id == transaction_id
        )
        return next(iter(paid), None)

    def add(self, order: PendingPaymentOrder) -> None:
        order.id = self._store.next_id("orders")
        self._rows.put(order.id, order)

    async def save(self, order: AnyOrder) -> None:
        self._rows.put(order.id, order)
