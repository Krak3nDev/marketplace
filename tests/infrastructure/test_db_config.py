"""The database settings: one DATABASE_URL (a hosting platform) or the separate POSTGRES_* variables (local, tests)."""

import pytest

from marketplace.infrastructure.config import DbConfig

POSTGRES_VARIABLES = {
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5433",
    "POSTGRES_USER": "local",
    "POSTGRES_PASSWORD": "local-password",
    "POSTGRES_DB": "marketplace",
}


def test_a_platform_connection_string_is_used_with_the_psycopg_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in POSTGRES_VARIABLES.items():
        monkeypatch.setenv(name, value)
    # the shape of Render's internal connection string: no port
    monkeypatch.setenv("DATABASE_URL", "postgresql://shop:p%40ss@dpg-internal-a/shop_db")
    db = DbConfig.from_env()
    assert db == DbConfig(host="dpg-internal-a", port=5432, user="shop", password="p@ss", database="shop_db")
    assert db.url == "postgresql+psycopg://shop:p%40ss@dpg-internal-a:5432/shop_db"


def test_without_a_connection_string_the_postgres_variables_are_used(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", " ")
    for name, value in POSTGRES_VARIABLES.items():
        monkeypatch.setenv(name, value)
    assert DbConfig.from_env() == DbConfig(
        host="localhost", port=5433, user="local", password="local-password", database="marketplace"
    )


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("mysql://shop:pass@host/shop_db", "must be a postgresql:// URL"),
        ("postgresql://shop@host/shop_db", "must name the host, user, password and database"),
        ("postgresql://shop:pass@host", "must name the host, user, password and database"),
    ],
)
def test_a_connection_string_that_cannot_work_is_refused(url: str, reason: str) -> None:
    with pytest.raises(RuntimeError, match=reason):
        DbConfig.from_url(url)
