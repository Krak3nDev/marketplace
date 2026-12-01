import logging
import re
import time
from typing import Final

import psycopg
from sqlalchemy import event, text
from sqlalchemy.engine import Connection, ExceptionContext
from sqlalchemy.engine.interfaces import DBAPICursor, ExecutionContext
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from marketplace.infrastructure.config import DbConfig

__all__ = ["check_database", "create_engine", "create_session_pool", "describe_statement", "is_database_unavailable"]

db_logger = logging.getLogger("marketplace.db")
STARTED_AT = "marketplace_started_at"
CONNECT_TIMEOUT_SECONDS: Final = 5
# At most 20 connections per process (Task 5, adr/0020). The old 20 + 200 overflow let one overloaded process ask
# for 220 while PostgreSQL allows 100 (max_connections): the baseline load got "too many clients" refusals (503s),
# and a second instance during a blue-green deploy, or a migration, would have none left. Little's law: ~100
# req/s holding a connection ~5 ms on average needs ~0.5; the rest is headroom. Beyond 20, a request waits up to
# POOL_TIMEOUT_SECONDS for a free one and then gets 503 (is_database_unavailable: pool timeout).
POOL_SIZE: Final = 10
MAX_OVERFLOW: Final = 10
POOL_TIMEOUT_SECONDS: Final = 5

# a table after FROM / JOIN; not a subquery `(SELECT ...` and not a function call `extract(epoch FROM max(...))`
_READ_TABLE: Final = re.compile(r"\b(?:FROM|JOIN)\s+([A-Za-z_][A-Za-z0-9_]*)\b(?!\s*\()", re.IGNORECASE)
_WRITE_TABLE: Final = {
    "INSERT": re.compile(r"\bINTO\s+([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE),
    "UPDATE": re.compile(r"\bUPDATE\s+([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE),
    "DELETE": re.compile(r"\bFROM\s+([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE),
}


def create_engine(db: DbConfig) -> AsyncEngine:
    engine = create_async_engine(
        db.url,
        query_cache_size=1200,
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout=POOL_TIMEOUT_SECONDS,
        echo=False,
        # SQLAlchemy leaves the bound values out of its error text; the driver's own message can still repeat one
        # (a unique violation's DETAIL), which is why no log line prints exception messages (main/web_errors.py)
        hide_parameters=True,
        # a connection the server dropped (e.g. a restart) is replaced instead of failing the next request
        pool_pre_ping=True,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )
    _log_database_operations(engine)
    return engine


def create_session_pool(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    session_pool = async_sessionmaker(bind=engine, expire_on_commit=False)
    return session_pool


async def check_database(engine: AsyncEngine) -> None:
    """Open the pool's first connection and ask the server for its time: an unreachable database fails here."""
    async with engine.connect() as connection:
        server_time = (await connection.execute(text("SELECT now()"))).scalar_one()
    db_logger.info("database ready, server time %s", server_time)


# SQLSTATE classes of a failed source, not of a refused statement: 08 connection exception; 57P01-03 the server
# shuts down, crashed or does not accept connections yet (57014 query_canceled is not among them)
_SOURCE_FAILURE_STATES: Final = ("08", "57P")


def is_database_unavailable(error: BaseException) -> bool:
    """The database cannot be reached (refused, dropped, shutting down) or the pool has no free connection.

    Such a failure is the source's, not the request's: worth answering 503 (try again later). A statement the
    database refused (a deadlock, a bad value, a cancelled query) is not one of them.
    """
    if isinstance(error, PoolTimeoutError):
        return True
    if not isinstance(error, DBAPIError):
        return False
    if error.connection_invalidated:
        return True
    if not isinstance(error.orig, psycopg.OperationalError):
        return False
    state = error.orig.sqlstate
    return state is None or state.startswith(_SOURCE_FAILURE_STATES)


def describe_statement(statement: str) -> str:
    """The SQL verb and the tables it touches, e.g. 'UPDATE orders' or 'SELECT orders,order_items'.

    Never the values: they may be personal data.
    """
    words = statement.split(maxsplit=1)
    verb = words[0].upper() if words else "?"
    write_table = _WRITE_TABLE.get(verb)
    if write_table is not None:
        found = write_table.search(statement)
        return f"{verb} {found.group(1) if found else '?'}"
    if verb != "SELECT":
        return verb
    tables = list(dict.fromkeys(match.group(1) for match in _READ_TABLE.finditer(statement)))
    return f"SELECT {','.join(tables)}" if tables else "SELECT"


def _log_database_operations(engine: AsyncEngine) -> None:
    """Every SQL statement and its result, and every COMMIT / ROLLBACK, is logged.

    The business-process id is added by the log filter (logging.json), not here.
    """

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
        db_logger.debug("db %s -> rows=%s in %.1f ms", describe_statement(statement), cursor.rowcount, elapsed_ms)

    def failed(context: ExceptionContext) -> None:
        operation = describe_statement(context.statement) if context.statement else "connection"
        db_logger.warning("db %s failed: %s", operation, type(context.original_exception).__name__)

    def committed(conn: Connection) -> None:
        db_logger.debug("db COMMIT")

    def rolled_back(conn: Connection) -> None:
        db_logger.debug("db ROLLBACK")

    event.listen(engine.sync_engine, "before_cursor_execute", started)
    event.listen(engine.sync_engine, "after_cursor_execute", finished)
    event.listen(engine.sync_engine, "handle_error", failed)
    event.listen(engine.sync_engine, "commit", committed)
    event.listen(engine.sync_engine, "rollback", rolled_back)
