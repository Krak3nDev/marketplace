from typing import Protocol

from marketplace.domain.entities.session import Session

__all__ = ["SessionRepository"]


class SessionRepository(Protocol):
    async def by_id(self, session_id: str) -> Session | None: ...

    def add(self, session: Session) -> None: ...
