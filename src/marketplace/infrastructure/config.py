"""Settings of the adapters (database, payment provider), read from the environment by main/config.py."""

import os
from dataclasses import dataclass

from sqlalchemy import URL, make_url

__all__ = ["DbConfig", "PaymentConfig"]


@dataclass(frozen=True)
class DbConfig:
    host: str
    password: str
    user: str
    database: str
    port: int = 5432

    @property
    def url(
        self,
        driver: str = "psycopg",
        host: str | None = None,
        port: int | None = None,
    ) -> str:
        if not host:
            host = self.host
        if not port:
            port = self.port

        url = URL.create(
            drivername=f"postgresql+{driver}",
            username=self.user,
            password=self.password,
            host=host,
            port=port,
            database=self.database,
        )
        return url.render_as_string(hide_password=False)

    @classmethod
    def from_env(cls) -> "DbConfig":
        # a hosting platform gives one connection string (Render: `fromDatabase.connectionString`); locally and in
        # tests the separate POSTGRES_* variables are used
        if database_url := os.environ.get("DATABASE_URL", "").strip():
            return cls.from_url(database_url)
        return cls(
            host=os.environ["POSTGRES_HOST"],
            password=os.environ["POSTGRES_PASSWORD"],
            user=os.environ["POSTGRES_USER"],
            database=os.environ["POSTGRES_DB"],
            port=int(os.environ["POSTGRES_PORT"]),
        )

    @classmethod
    def from_url(cls, database_url: str) -> "DbConfig":
        url = make_url(database_url)
        if url.get_backend_name() != "postgresql":
            raise RuntimeError(f"DATABASE_URL must be a postgresql:// URL, not {url.get_backend_name()}://")
        if not (url.host and url.username and url.password and url.database):
            raise RuntimeError("DATABASE_URL must name the host, user, password and database")
        return cls(
            host=url.host,
            password=url.password,
            user=url.username,
            database=url.database,
            port=url.port or 5433,
        )


@dataclass(frozen=True)
class PaymentConfig:
    webhook_secret: str

    @classmethod
    def from_env(cls) -> "PaymentConfig":
        # no default: an empty or known secret would let anyone sign "payment succeeded"
        secret = os.environ.get("PAYMENT_WEBHOOK_SECRET", "").strip()
        if not secret:
            raise RuntimeError("PAYMENT_WEBHOOK_SECRET must be set to the payment provider's webhook secret")
        return cls(webhook_secret=secret)
