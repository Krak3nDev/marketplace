import bcrypt

from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.value_objects import Password, PasswordHash

__all__ = ["Hasher"]


class Hasher(PasswordHasher):
    def hash(self, password: Password) -> PasswordHash:
        return PasswordHash(bcrypt.hashpw(password.value.encode(), bcrypt.gensalt()).decode())

    def verify(self, password: Password, password_hash: PasswordHash) -> bool:
        return bcrypt.checkpw(password.value.encode(), password_hash.value.encode())
