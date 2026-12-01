from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg.errors import UniqueViolation as PostgresUniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.transaction_manager import TransactionManager, UniqueViolation

__all__ = ["SQLTransactionManager", "unique_keys_checked"]


@asynccontextmanager
async def unique_keys_checked(session: AsyncSession) -> AsyncIterator[None]:
    """A unique violation (SQLSTATE 23505) of a write inside becomes the application's UniqueViolation.

    The transaction is rolled back first (PostgreSQL has aborted it anyway), so the command may read again, e.g.
    the row that won. Only the constraint's name is kept; any other IntegrityError is re-raised as it is.
    """
    try:
        yield
    except IntegrityError as error:
        if not isinstance(error.orig, PostgresUniqueViolation):
            raise
        await session.rollback()
        raise UniqueViolation(error.orig.diag.constraint_name or "unknown") from error


class SQLTransactionManager(TransactionManager):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def commit(self) -> None:
        async with unique_keys_checked(self.session):
            await self.session.commit()

    async def flush(self) -> None:
        async with unique_keys_checked(self.session):
            await self.session.flush()
