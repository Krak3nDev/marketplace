from typing import Protocol

from marketplace.domain.entities.user.value_objects import Password, PasswordHash

__all__ = ["PasswordHasher"]


class PasswordHasher(Protocol):
    def hash(self, password: Password) -> PasswordHash: ...

    def verify(self, password: Password, password_hash: PasswordHash) -> bool: ...
