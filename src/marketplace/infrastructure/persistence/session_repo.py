from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.domain.entities.session import Session
from marketplace.domain.entities.session_repository import SessionRepository
from marketplace.infrastructure.persistence.base_repo import Repository

__all__ = ["SQLSessionRepository"]


class SQLSessionRepository(Repository[Session], SessionRepository):
    model = Session

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def by_id(self, session_id: str) -> Session | None:
        found: Session | None = await self._session.get(Session, session_id)
        return found
