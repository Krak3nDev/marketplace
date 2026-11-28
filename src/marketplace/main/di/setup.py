from dishka import AsyncContainer, make_async_container
from dishka.integrations.fastapi import FastapiProvider

from marketplace.main.config import Config, DbConfig, PaymentConfig
from marketplace.main.di.providers import (
    CategoryProvider,
    DbProvider,
    OrderProvider,
    ProductProvider,
    SellerProvider,
    UserProvider,
)


def setup_ioc_container(config: Config) -> AsyncContainer:
    container = make_async_container(
        FastapiProvider(),
        DbProvider(),
        UserProvider(),
        CategoryProvider(),
        SellerProvider(),
        ProductProvider(),
        OrderProvider(),
        context={
            Config: config,
            DbConfig: config.db,
            PaymentConfig: config.payment,
        },
    )
    return container
