import logging
import time

from sqlalchemy import event
from sqlalchemy.engine import Connection, ExceptionContext
from sqlalchemy.engine.interfaces import DBAPICursor, ExecutionContext
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from marketplace.infrastructure.config import DbConfig

__all__ = ["create_engine", "create_session_pool"]

db_logger = logging.getLogger("marketplace.db")
STARTED_AT = "marketplace_started_at"


def create_engine(db: DbConfig) -> AsyncEngine:
    engine = create_async_engine(
        db.url,
        query_cache_size=1200,
        pool_size=20,
        max_overflow=200,
        echo=False,
    )
    _log_database_operations(engine)
    return engine


def create_session_pool(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    session_pool = async_sessionmaker(bind=engine, expire_on_commit=False)
    return session_pool


def _operation(statement: str) -> str:
    """The SQL verb and its table, e.g. 'UPDATE orders' (no values: they may be personal data)."""
    words = statement.split()
    verb = words[0].upper() if words else "?"
    keyword = {"SELECT": "FROM", "INSERT": "INTO", "UPDATE": "UPDATE", "DELETE": "FROM"}.get(verb)
    if keyword is None:
        return verb
    upper = [word.upper() for word in words]
    table = words[upper.index(keyword) + 1] if keyword in upper[:-1] else "?"
    return f"{verb} {table.strip('()')}"


def _log_database_operations(engine: AsyncEngine) -> None:
    """Every SQL statement and its result is logged; the business-process id comes from the log filter."""

    def started(
        conn: Connection,
        cursor: DBAPICursor,
        statement: str,
        parameters: object,
        context: ExecutionContext | None,
        executemany: bool,
    ) -> None:
        conn.info[STARTED_AT] = time.perf_counter()

    def finished(
        conn: Connection,
        cursor: DBAPICursor,
        statement: str,
        parameters: object,
        context: ExecutionContext | None,
        executemany: bool,
    ) -> None:
        elapsed_ms = (time.perf_counter() - conn.info.pop(STARTED_AT, time.perf_counter())) * 1000
        db_logger.debug("db %s -> rows=%s in %.1f ms", _operation(statement), cursor.rowcount, elapsed_ms)

    def failed(context: ExceptionContext) -> None:
        statement = context.statement or ""
        db_logger.warning("db %s failed: %s", _operation(statement), type(context.original_exception).__name__)

    event.listen(engine.sync_engine, "before_cursor_execute", started)
    event.listen(engine.sync_engine, "after_cursor_execute", finished)
    event.listen(engine.sync_engine, "handle_error", failed)
