from password_hashing import AsyncPasswordHasher

from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.value_objects import Password, PasswordHash

__all__ = ["Hasher"]


class Hasher(PasswordHasher):
    """The domain's PasswordHasher port over the password-hashing library (packages/password-hashing).

    The library runs the hash off the event loop; this adapter only translates the value objects.
    """

    def __init__(self, hasher: AsyncPasswordHasher) -> None:
        self._hasher = hasher

    async def hash(self, password: Password) -> PasswordHash:
        return PasswordHash(await self._hasher.hash(password.value))

    async def verify(self, password: Password, password_hash: PasswordHash) -> bool:
        return await self._hasher.verify(password.value, password_hash.value)
