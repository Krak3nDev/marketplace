import logging
from typing import assert_never

from dishka import AsyncContainer, Provider, make_async_container
from dishka.integrations.fastapi import FastapiProvider
from sqlalchemy.ext.asyncio import AsyncEngine

from marketplace.infrastructure.memory.store import MemoryStore
from marketplace.infrastructure.persistence.setup import check_database
from marketplace.main.config import Config, DbConfig, MemoryStorage, PaymentConfig, PostgresStorage
from marketplace.main.di.providers import (
    CategoryProvider,
    OrderProvider,
    PasswordHashingProvider,
    ProductProvider,
    SellerProvider,
    UserProvider,
)
from marketplace.main.di.storage import MemoryStorageProvider, PostgresStorageProvider

__all__ = ["prepare_storage", "setup_ioc_container"]

logger = logging.getLogger(__name__)


def setup_ioc_container(config: Config) -> AsyncContainer:
    storage: Provider
    context: dict[type, object] = {Config: config, PaymentConfig: config.payment}
    match config.storage:
        case PostgresStorage(db=db):
            storage = PostgresStorageProvider()
            context[DbConfig] = db
        case MemoryStorage():
            storage = MemoryStorageProvider()
        case _:
            assert_never(config.storage)
    container = make_async_container(
        FastapiProvider(),
        storage,
        PasswordHashingProvider(),
        UserProvider(),
        CategoryProvider(),
        SellerProvider(),
        ProductProvider(),
        OrderProvider(),
        context=context,
    )
    return container


async def prepare_storage(container: AsyncContainer) -> None:
    """At startup, before the first request: open the database pool and check the server answers (fail fast)."""
    config = await container.get(Config)
    match config.storage:
        case PostgresStorage(db=db):
            try:
                await check_database(await container.get(AsyncEngine))
            except Exception as exc:
                logger.critical("database %s:%s is unreachable at startup: %s", db.host, db.port, type(exc).__name__)
                raise
        case MemoryStorage():
            store = await container.get(MemoryStore)
            logger.warning(
                "storage: in-memory prototype, no database; %d products of static seed data, lost on restart",
                len(store.products),
            )
        case _:
            assert_never(config.storage)
