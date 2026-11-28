import os
from dataclasses import dataclass
from typing import Final

from marketplace.infrastructure.config import DbConfig, PaymentConfig

__all__ = [
    "STORAGE_ENV",
    "Config",
    "DbConfig",
    "HashingConfig",
    "MemoryStorage",
    "PaymentConfig",
    "PostgresStorage",
    "Storage",
    "load_config",
]

STORAGE_ENV: Final = "MARKETPLACE_STORAGE"


@dataclass(frozen=True, kw_only=True)
class PostgresStorage:
    """The real application: PostgreSQL through SQLAlchemy."""

    db: DbConfig


@dataclass(frozen=True, kw_only=True)
class MemoryStorage:
    """The static-data prototype: seeded rows in this process's memory, no database (lost on restart)."""


type Storage = PostgresStorage | MemoryStorage


@dataclass(frozen=True, kw_only=True)
class HashingConfig:
    """Password hashing (packages/password-hashing): bcrypt's cost and the threads that compute it.

    Two threads and two hashes at once: a hash holds a CPU for ~0.2 s, the API runs on one or two CPUs
    (tasks/task5); more at once would only make each one slower. The rest wait without blocking the event loop.
    """

    bcrypt_rounds: int = 12
    threads: int = 2
    max_concurrent: int = 2


@dataclass(frozen=True, kw_only=True)
class Config:
    storage: Storage
    payment: PaymentConfig
    hashing: HashingConfig = HashingConfig()


def load_config() -> Config:
    """`MARKETPLACE_STORAGE=memory` runs the prototype without a database; the default is `postgres`."""
    mode = os.environ.get(STORAGE_ENV, "postgres").strip().lower()
    storage: Storage
    if mode == "postgres":
        storage = PostgresStorage(db=DbConfig.from_env())  # POSTGRES_* are read only when they are needed
    elif mode == "memory":
        storage = MemoryStorage()
    else:
        raise RuntimeError(f"{STORAGE_ENV} must be 'postgres' or 'memory', not {mode!r}")
    return Config(storage=storage, payment=PaymentConfig.from_env())
