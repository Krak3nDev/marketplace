from password_hashing import AsyncPasswordHasher, PasswordTooLong

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import InvalidValue
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.value_objects import Password, PasswordHash

__all__ = ["Hasher"]


class Hasher(PasswordHasher):
    """The domain's PasswordHasher port over the password-hashing library (packages/password-hashing).

    The library runs the hash off the event loop; this adapter only translates the value objects, and a password
    longer than the algorithm takes into the 422 every other invalid password gets.
    """

    def __init__(self, hasher: AsyncPasswordHasher) -> None:
        self._hasher = hasher

    async def hash(self, password: Password) -> PasswordHash:
        try:
            return PasswordHash(await self._hasher.hash(password.value))
        except PasswordTooLong as too_long:
            raise InvalidValue(
                code=ErrorCode.DOMAIN_PASSWORD_INVALID, message=f"Password must be at most {too_long.limit} bytes"
            ) from too_long

    async def verify(self, password: Password, password_hash: PasswordHash) -> bool:
        return await self._hasher.verify(password.value, password_hash.value)
