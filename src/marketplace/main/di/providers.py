from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

from dishka import Provider, Scope, provide
from password_hashing import AsyncPasswordHasher, BlockingRunner, HashAlgorithm
from password_hashing.bcrypt_algorithm import BcryptAlgorithm
from password_hashing.runners import ExecutorRunner

from marketplace.application.category.commands import (
    CreateCategoryCommand,
    DeleteCategoryCommand,
    UpdateCategoryCommand,
)
from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.payment_provider import PaymentProvider
from marketplace.application.common.session_id_source import SessionIdSource
from marketplace.application.order.cancel_order import CancelOrderCommand
from marketplace.application.order.checkout_order import CheckoutOrderCommand
from marketplace.application.order.confirm_payment import ConfirmPaymentCommand
from marketplace.application.order.fulfill_order import FulfillOrderCommand
from marketplace.application.product.archive_product import ArchiveProductCommand
from marketplace.application.product.create_product import CreateProductCommand
from marketplace.application.product.update_product import UpdateProductCommand
from marketplace.application.seller.commands import OpenShopCommand, UpdateShopCommand
from marketplace.application.user.log_in import LogInCommand
from marketplace.application.user.log_out import LogOutCommand
from marketplace.application.user.register import RegisterUserCommand
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.infrastructure.hasher import Hasher
from marketplace.infrastructure.payment_provider import HmacPaymentProvider
from marketplace.infrastructure.session_id_provider import HTTPIdentityProvider
from marketplace.main.config import Config
from marketplace.presentation.web.cookies import RequestSessionIdSource

__all__ = [
    "CategoryProvider",
    "OrderProvider",
    "PasswordHashingProvider",
    "ProductProvider",
    "SellerProvider",
    "UserProvider",
]

# Commands and the adapters that do not depend on the storage. Repositories, the TransactionManager and the
# read-side *Query classes come from main/di/storage.py: PostgreSQL, or the in-memory prototype.


class PasswordHashingProvider(Provider):
    """The password-hashing library, wired (adr/0019): the library owns no resource, the container does.

    The thread pool is created here and shut down when the container closes; the library only gets it as a
    BlockingRunner. Which algorithm (bcrypt, its cost) is chosen here too: the library's core does not know it.
    """

    scope = Scope.APP

    @provide
    def executor(self, config: Config) -> Iterator[ThreadPoolExecutor]:
        executor = ThreadPoolExecutor(max_workers=config.hashing.threads, thread_name_prefix="password-hashing")
        yield executor
        executor.shutdown(wait=True, cancel_futures=True)

    @provide
    def runner(self, executor: ThreadPoolExecutor) -> BlockingRunner:
        return ExecutorRunner(executor)

    @provide
    def algorithm(self, config: Config) -> HashAlgorithm:
        return BcryptAlgorithm(rounds=config.hashing.bcrypt_rounds)

    @provide
    def async_hasher(self, algorithm: HashAlgorithm, runner: BlockingRunner, config: Config) -> AsyncPasswordHasher:
        return AsyncPasswordHasher(algorithm=algorithm, runner=runner, max_concurrent=config.hashing.max_concurrent)

    hasher = provide(source=Hasher, provides=PasswordHasher)


class UserProvider(Provider):
    register = provide(scope=Scope.REQUEST, source=RegisterUserCommand)
    log_in = provide(scope=Scope.REQUEST, source=LogInCommand)
    log_out = provide(scope=Scope.REQUEST, source=LogOutCommand)
    http_identity_provider = provide(source=HTTPIdentityProvider, provides=IdProvider, scope=Scope.REQUEST)
    session_id_source = provide(source=RequestSessionIdSource, provides=SessionIdSource, scope=Scope.REQUEST)


class CategoryProvider(Provider):
    create_category = provide(scope=Scope.REQUEST, source=CreateCategoryCommand)
    update_category = provide(scope=Scope.REQUEST, source=UpdateCategoryCommand)
    delete_category = provide(scope=Scope.REQUEST, source=DeleteCategoryCommand)


class SellerProvider(Provider):
    open_shop = provide(scope=Scope.REQUEST, source=OpenShopCommand)
    update_shop = provide(scope=Scope.REQUEST, source=UpdateShopCommand)


class ProductProvider(Provider):
    create_product = provide(scope=Scope.REQUEST, source=CreateProductCommand)
    update_product = provide(scope=Scope.REQUEST, source=UpdateProductCommand)
    archive_product = provide(scope=Scope.REQUEST, source=ArchiveProductCommand)


class OrderProvider(Provider):
    checkout_order = provide(scope=Scope.REQUEST, source=CheckoutOrderCommand)
    payment_provider = provide(scope=Scope.APP, source=HmacPaymentProvider, provides=PaymentProvider)
    confirm_payment = provide(scope=Scope.REQUEST, source=ConfirmPaymentCommand)
    fulfill_order = provide(scope=Scope.REQUEST, source=FulfillOrderCommand)
    cancel_order = provide(scope=Scope.REQUEST, source=CancelOrderCommand)
