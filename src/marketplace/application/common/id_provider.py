from typing import Protocol

__all__ = ["IdProvider"]


class IdProvider(Protocol):
    async def get_current_user_id(self) -> int:
        """The signed-in user's id; raises UnauthenticatedException (401) when there is no live session."""
        ...
