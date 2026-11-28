from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm.attributes import set_committed_value

from marketplace.domain.entities.session import Session
from marketplace.domain.entities.session_repository import SessionRepository
from marketplace.infrastructure.persistence.base_repo import Repository
from marketplace.infrastructure.persistence.tables.sessions import sessions_table

__all__ = ["SQLSessionRepository"]


class SQLSessionRepository(Repository[Session], SessionRepository):
    model = Session

    def __init__(self, session: AsyncSession, session_pool: async_sessionmaker[AsyncSession]) -> None:
        super().__init__(session)
        self._session_pool = session_pool

    async def by_id(self, session_id: str) -> Session | None:
        if self._session.in_transaction():  # the request already holds a connection: read on it
            found: Session | None = await self._session.get(Session, session_id)
            return found
        # Usually the first statement of a request (who is signed in). Read it on a short connection of its own and
        # attach the row without a query, so the request takes no connection yet: otherwise it would hold one
        # "idle in transaction" while save_expiry waits for a second — with every pooled connection held that way
        # nobody gets the second one, a pool deadlock until the timeout (Task 5, final-x3: 20 of 20 idle).
        async with self._session_pool() as own:
            loaded: Session | None = await own.get(Session, session_id)
        return None if loaded is None else await self._session.merge(loaded, load=False)

    async def save_expiry(self, session: Session) -> None:
        # a separate short transaction: committing the request's own session here would commit a command half-way
        async with self._session_pool() as own, own.begin():
            await own.execute(
                update(sessions_table)
                .where(sessions_table.c.session_id == session.session_id)
                .values(expires_at=session.expires_at)
            )
        # already stored: otherwise the request's own transaction would autoflush the same UPDATE a second time
        set_committed_value(session, "expires_at", session.expires_at)
