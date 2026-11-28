from dataclasses import dataclass

from marketplace.infrastructure.config import DbConfig, PaymentConfig

__all__ = ["Config", "DbConfig", "PaymentConfig", "load_config"]


@dataclass
class Config:
    db: DbConfig
    payment: PaymentConfig


def load_config() -> Config:
    db = DbConfig.from_env()

    return Config(
        db=db,
        payment=PaymentConfig.from_env(),
    )
