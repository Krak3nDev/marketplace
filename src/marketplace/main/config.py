import os
from dataclasses import dataclass
from typing import Final

from marketplace.infrastructure.config import DbConfig, PaymentConfig

__all__ = [
    "HASHING_THREADS_ENV",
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
HASHING_THREADS_ENV: Final = "PASSWORD_HASHING_THREADS"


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

    A hash holds a CPU for ~0.2 s, so more hashes at once than the instance has CPUs only makes each one slower;
    the rest wait without blocking the event loop. PASSWORD_HASHING_THREADS sets threads and hashes at once
    (the instance's CPU count). Default 1: on a 1-CPU container two threads got it throttled ~21 s a minute and
    p95 57.7 ms, one thread ~3 s and p95 16.8 ms (docs/evidence/task5/after, after-threads-1).
    """

    bcrypt_rounds: int = 12
    threads: int = 1
    max_concurrent: int = 1

    @classmethod
    def from_env(cls) -> "HashingConfig":
        raw = os.environ.get(HASHING_THREADS_ENV, "").strip()
        if not raw:
            return cls()
        if not raw.isdigit() or int(raw) < 1:
            raise RuntimeError(f"{HASHING_THREADS_ENV} must be a whole number of threads, at least 1, not {raw!r}")
        return cls(threads=int(raw), max_concurrent=int(raw))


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
    return Config(storage=storage, payment=PaymentConfig.from_env(), hashing=HashingConfig.from_env())
