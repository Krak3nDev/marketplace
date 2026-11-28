from typing import Protocol

from marketplace.domain.entities.session import Session

__all__ = ["SessionRepository"]


class SessionRepository(Protocol):
    async def by_id(self, session_id: str) -> Session | None: ...

    def add(self, session: Session) -> None: ...

    async def save_expiry(self, session: Session) -> None:
        """Persist the sliding expiry right away, in its own transaction.

        A request that only reads never commits its unit of work, so the extension would be lost otherwise;
        a command keeps committing its own changes as before.
        """
        ...
