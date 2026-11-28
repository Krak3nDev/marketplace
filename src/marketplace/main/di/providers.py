from typing import AsyncIterable

from dishka import AnyOf, Provider, Scope, provide
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

from marketplace.application.category.commands import (
    CreateCategoryCommand,
    DeleteCategoryCommand,
    UpdateCategoryCommand,
)
from marketplace.application.category.queries import GetCategoryQuery, ListCategoriesQuery
from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.payment_provider import PaymentProvider
from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.application.order.cancel_order import CancelOrderCommand
from marketplace.application.order.checkout_order import CheckoutOrderCommand
from marketplace.application.order.confirm_payment import ConfirmPaymentCommand
from marketplace.application.order.daily_revenue import DailyRevenueQuery
from marketplace.application.order.fulfill_order import FulfillOrderCommand
from marketplace.application.order.list_my_orders import ListMyOrdersQuery
from marketplace.application.order.order_status_stats import OrderStatusStatsQuery
from marketplace.application.product.archive_product import ArchiveProductCommand
from marketplace.application.product.create_product import CreateProductCommand
from marketplace.application.product.queries import GetProductQuery, ListProductsQuery
from marketplace.application.product.update_product import UpdateProductCommand
from marketplace.application.seller.create import CreateSeller
from marketplace.application.seller.current_shop import CurrentShopQuery
from marketplace.application.seller.get import GetSeller
from marketplace.application.seller.list import ListSellers
from marketplace.application.seller.update import UpdateSeller
from marketplace.application.user.log_in import LogInCommand
from marketplace.application.user.log_out import LogOutCommand
from marketplace.application.user.register import RegisterUserCommand
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.entities.seller.factory import SellerFactory
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.entities.session_repository import SessionRepository
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.infrastructure.hasher import Hasher
from marketplace.infrastructure.payment_provider import HmacPaymentProvider
from marketplace.infrastructure.persistence.category_repo import (
    SQLCategoryRepository,
)
from marketplace.infrastructure.persistence.order_repo import (
    SQLOrderRepository,
)
from marketplace.infrastructure.persistence.product_repo import (
    SQLProductRepository,
)
from marketplace.infrastructure.persistence.seller_repo import (
    SQLSellerRepository,
)
from marketplace.infrastructure.persistence.session_repo import (
    SQLSessionRepository,
)
from marketplace.infrastructure.persistence.setup import (
    create_engine,
    create_session_pool,
)
from marketplace.infrastructure.persistence.transaction_manager import (
    SQLTransactionManager,
)
from marketplace.infrastructure.persistence.user_repo import SQLUserRepository
from marketplace.infrastructure.session_id_provider import (
    FastAPISessionIDGetter,
    HTTPIdentityProvider,
    SessionIDGetter,
)
from marketplace.main.config import DbConfig


class UserProvider(Provider):
    user_repo = provide(
        scope=Scope.REQUEST,
        source=SQLUserRepository,
        provides=AnyOf[UserRepository, SQLUserRepository],
    )
    hasher = provide(scope=Scope.APP, source=Hasher, provides=PasswordHasher)
    register = provide(scope=Scope.REQUEST, source=RegisterUserCommand)
    log_in = provide(scope=Scope.REQUEST, source=LogInCommand)
    log_out = provide(scope=Scope.REQUEST, source=LogOutCommand)
    http_identity_provider = provide(source=HTTPIdentityProvider, provides=IdProvider, scope=Scope.REQUEST)
    session_id_getter = provide(source=FastAPISessionIDGetter, provides=SessionIDGetter, scope=Scope.REQUEST)
    session_repo = provide(
        scope=Scope.REQUEST,
        source=SQLSessionRepository,
        provides=AnyOf[SessionRepository, SQLSessionRepository],
    )


class DbProvider(Provider):
    @provide(scope=Scope.APP)
    def engine(self, db_config: DbConfig) -> AsyncEngine:
        return create_engine(db_config)

    @provide(scope=Scope.APP)
    async def session_pool(self, engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
        return create_session_pool(engine)

    @provide(scope=Scope.REQUEST)
    async def session(self, session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterable[AsyncSession]:
        async with session_factory() as session:
            yield session

    transaction_manager = provide(
        source=SQLTransactionManager,
        provides=TransactionManager,
        scope=Scope.REQUEST,
    )


class CategoryProvider(Provider):
    category_repo = provide(
        scope=Scope.REQUEST,
        source=SQLCategoryRepository,
        provides=AnyOf[CategoryRepository, SQLCategoryRepository],
    )
    create_category = provide(scope=Scope.REQUEST, source=CreateCategoryCommand)
    update_category = provide(scope=Scope.REQUEST, source=UpdateCategoryCommand)
    delete_category = provide(scope=Scope.REQUEST, source=DeleteCategoryCommand)
    get_category = provide(scope=Scope.REQUEST, source=GetCategoryQuery)
    list_categories = provide(scope=Scope.REQUEST, source=ListCategoriesQuery)


class SellerProvider(Provider):
    seller_repo = provide(
        scope=Scope.REQUEST,
        source=SQLSellerRepository,
        provides=AnyOf[SellerRepository, SQLSellerRepository],
    )
    factory = provide(scope=Scope.REQUEST, source=SellerFactory)
    create_seller = provide(scope=Scope.REQUEST, source=CreateSeller)
    update_seller = provide(scope=Scope.REQUEST, source=UpdateSeller)
    get_seller = provide(scope=Scope.REQUEST, source=GetSeller)
    list_sellers = provide(scope=Scope.REQUEST, source=ListSellers)
    current_shop = provide(scope=Scope.REQUEST, source=CurrentShopQuery)


class ProductProvider(Provider):
    product_repo = provide(
        scope=Scope.REQUEST,
        source=SQLProductRepository,
        provides=AnyOf[ProductRepository, SQLProductRepository],
    )
    create_product = provide(scope=Scope.REQUEST, source=CreateProductCommand)
    update_product = provide(scope=Scope.REQUEST, source=UpdateProductCommand)
    archive_product = provide(scope=Scope.REQUEST, source=ArchiveProductCommand)
    list_products = provide(scope=Scope.REQUEST, source=ListProductsQuery)
    get_product = provide(scope=Scope.REQUEST, source=GetProductQuery)


class OrderProvider(Provider):
    order_repo = provide(
        source=SQLOrderRepository,
        scope=Scope.REQUEST,
        provides=AnyOf[OrderRepository, SQLOrderRepository],
    )
    checkout_order = provide(scope=Scope.REQUEST, source=CheckoutOrderCommand)
    payment_provider = provide(scope=Scope.APP, source=HmacPaymentProvider, provides=PaymentProvider)
    confirm_payment = provide(scope=Scope.REQUEST, source=ConfirmPaymentCommand)
    fulfill_order = provide(scope=Scope.REQUEST, source=FulfillOrderCommand)
    cancel_order = provide(scope=Scope.REQUEST, source=CancelOrderCommand)
    user_orders_query = provide(scope=Scope.REQUEST, source=ListMyOrdersQuery)
    status_stats_query = provide(scope=Scope.REQUEST, source=OrderStatusStatsQuery)
    daily_revenue_query = provide(scope=Scope.REQUEST, source=DailyRevenueQuery)
