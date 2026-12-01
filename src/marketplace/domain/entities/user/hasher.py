from typing import Protocol

from marketplace.domain.entities.user.value_objects import Password, PasswordHash

__all__ = ["PasswordHasher"]


class PasswordHasher(Protocol):
    """Async: a hash costs ~0.2 s of CPU, so an implementation must not compute it on the event loop."""

    async def hash(self, password: Password) -> PasswordHash: ...

    async def verify(self, password: Password, password_hash: PasswordHash) -> bool: ...
