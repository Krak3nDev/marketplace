"""The storage side of the container, chosen by MARKETPLACE_STORAGE: PostgreSQL, or the static-data prototype.

Each provider gives every repository port, the TransactionManager and every read-side *Query; the commands in
providers.py depend only on the ports, so they run unchanged on either.
"""

from collections.abc import AsyncIterable

from dishka import AnyOf, Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from marketplace.application.category.queries import GetCategoryQuery, ListCategoriesQuery
from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.application.order.daily_revenue import DailyRevenueQuery
from marketplace.application.order.list_my_orders import ListMyOrdersQuery
from marketplace.application.order.order_status_stats import OrderStatusStatsQuery
from marketplace.application.product.queries import GetProductQuery, ListProductsQuery
from marketplace.application.seller.current_shop import CurrentShopQuery
from marketplace.application.seller.queries import GetSellerQuery, ListSellersQuery
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.entities.session_repository import SessionRepository
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.infrastructure.config import DbConfig
from marketplace.infrastructure.memory.queries import (
    MemoryCurrentShopQuery,
    MemoryDailyRevenueQuery,
    MemoryGetCategoryQuery,
    MemoryGetProductQuery,
    MemoryGetSellerQuery,
    MemoryListCategoriesQuery,
    MemoryListMyOrdersQuery,
    MemoryListProductsQuery,
    MemoryListSellersQuery,
    MemoryOrderStatusStatsQuery,
)
from marketplace.infrastructure.memory.repositories import (
    MemoryCategoryRepository,
    MemoryOrderRepository,
    MemoryProductRepository,
    MemorySellerRepository,
    MemorySessionRepository,
    MemoryTransactionManager,
    MemoryUserRepository,
)
from marketplace.infrastructure.memory.seed import seeded_store
from marketplace.infrastructure.memory.store import MemoryStore, MemoryUnitOfWork
from marketplace.infrastructure.persistence.category_repo import SQLCategoryRepository
from marketplace.infrastructure.persistence.order_repo import SQLOrderRepository
from marketplace.infrastructure.persistence.product_repo import SQLProductRepository
from marketplace.infrastructure.persistence.seller_repo import SQLSellerRepository
from marketplace.infrastructure.persistence.session_repo import SQLSessionRepository
from marketplace.infrastructure.persistence.setup import create_engine, create_session_pool
from marketplace.infrastructure.persistence.transaction_manager import SQLTransactionManager
from marketplace.infrastructure.persistence.user_repo import SQLUserRepository

__all__ = ["MemoryStorageProvider", "PostgresStorageProvider"]


class PostgresStorageProvider(Provider):
    @provide(scope=Scope.APP)
    async def engine(self, db_config: DbConfig) -> AsyncIterable[AsyncEngine]:
        engine = create_engine(db_config)
        yield engine
        await engine.dispose()

    @provide(scope=Scope.APP)
    async def session_pool(self, engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
        return create_session_pool(engine)

    @provide(scope=Scope.REQUEST)
    async def session(self, session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterable[AsyncSession]:
        async with session_factory() as session:
            yield session

    transaction_manager = provide(source=SQLTransactionManager, provides=TransactionManager, scope=Scope.REQUEST)

    user_repo = provide(
        scope=Scope.REQUEST, source=SQLUserRepository, provides=AnyOf[UserRepository, SQLUserRepository]
    )
    session_repo = provide(
        scope=Scope.REQUEST, source=SQLSessionRepository, provides=AnyOf[SessionRepository, SQLSessionRepository]
    )
    seller_repo = provide(
        scope=Scope.REQUEST, source=SQLSellerRepository, provides=AnyOf[SellerRepository, SQLSellerRepository]
    )
    category_repo = provide(
        scope=Scope.REQUEST, source=SQLCategoryRepository, provides=AnyOf[CategoryRepository, SQLCategoryRepository]
    )
    product_repo = provide(
        scope=Scope.REQUEST, source=SQLProductRepository, provides=AnyOf[ProductRepository, SQLProductRepository]
    )
    order_repo = provide(
        scope=Scope.REQUEST, source=SQLOrderRepository, provides=AnyOf[OrderRepository, SQLOrderRepository]
    )

    get_category = provide(scope=Scope.REQUEST, source=GetCategoryQuery)
    list_categories = provide(scope=Scope.REQUEST, source=ListCategoriesQuery)
    get_seller = provide(scope=Scope.REQUEST, source=GetSellerQuery)
    list_sellers = provide(scope=Scope.REQUEST, source=ListSellersQuery)
    current_shop = provide(scope=Scope.REQUEST, source=CurrentShopQuery)
    get_product = provide(scope=Scope.REQUEST, source=GetProductQuery)
    list_products = provide(scope=Scope.REQUEST, source=ListProductsQuery)
    my_orders = provide(scope=Scope.REQUEST, source=ListMyOrdersQuery)
    status_stats = provide(scope=Scope.REQUEST, source=OrderStatusStatsQuery)
    daily_revenue = provide(scope=Scope.REQUEST, source=DailyRevenueQuery)


class MemoryStorageProvider(Provider):
    @provide(scope=Scope.APP)
    async def store(self, hasher: PasswordHasher) -> MemoryStore:
        return await seeded_store(hasher)

    @provide(scope=Scope.REQUEST)
    async def unit_of_work(self, store: MemoryStore) -> AsyncIterable[MemoryUnitOfWork]:
        unit_of_work = MemoryUnitOfWork(store)
        try:
            yield unit_of_work
        finally:
            unit_of_work.close()  # whatever was not committed is dropped, like a rolled-back transaction

    transaction_manager = provide(source=MemoryTransactionManager, provides=TransactionManager, scope=Scope.REQUEST)

    user_repo = provide(scope=Scope.REQUEST, source=MemoryUserRepository, provides=UserRepository)
    session_repo = provide(scope=Scope.REQUEST, source=MemorySessionRepository, provides=SessionRepository)
    seller_repo = provide(scope=Scope.REQUEST, source=MemorySellerRepository, provides=SellerRepository)
    category_repo = provide(scope=Scope.REQUEST, source=MemoryCategoryRepository, provides=CategoryRepository)
    product_repo = provide(scope=Scope.REQUEST, source=MemoryProductRepository, provides=ProductRepository)
    order_repo = provide(scope=Scope.REQUEST, source=MemoryOrderRepository, provides=OrderRepository)

    get_category = provide(scope=Scope.REQUEST, source=MemoryGetCategoryQuery, provides=GetCategoryQuery)
    list_categories = provide(scope=Scope.REQUEST, source=MemoryListCategoriesQuery, provides=ListCategoriesQuery)
    get_seller = provide(scope=Scope.REQUEST, source=MemoryGetSellerQuery, provides=GetSellerQuery)
    list_sellers = provide(scope=Scope.REQUEST, source=MemoryListSellersQuery, provides=ListSellersQuery)
    current_shop = provide(scope=Scope.REQUEST, source=MemoryCurrentShopQuery, provides=CurrentShopQuery)
    get_product = provide(scope=Scope.REQUEST, source=MemoryGetProductQuery, provides=GetProductQuery)
    list_products = provide(scope=Scope.REQUEST, source=MemoryListProductsQuery, provides=ListProductsQuery)
    my_orders = provide(scope=Scope.REQUEST, source=MemoryListMyOrdersQuery, provides=ListMyOrdersQuery)
    status_stats = provide(scope=Scope.REQUEST, source=MemoryOrderStatusStatsQuery, provides=OrderStatusStatsQuery)
    daily_revenue = provide(scope=Scope.REQUEST, source=MemoryDailyRevenueQuery, provides=DailyRevenueQuery)
