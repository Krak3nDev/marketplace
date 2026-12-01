"""bcrypt as a HashAlgorithm: the only module that imports an algorithm library (extra `password-hashing[bcrypt]`)."""

from typing import Final

import bcrypt

__all__ = ["BCRYPT_MAX_PASSWORD_BYTES", "BcryptAlgorithm"]

BCRYPT_MAX_PASSWORD_BYTES: Final = 72  # bcrypt reads at most 72 bytes; bcrypt>=5 raises instead of truncating
MIN_ROUNDS: Final = 4
MAX_ROUNDS: Final = 31


class BcryptAlgorithm:
    """bcrypt with a fixed cost (`rounds`: 2**rounds iterations; 12 is bcrypt's default, ~0.2 s on one core)."""

    def __init__(self, *, rounds: int = 12) -> None:
        if not MIN_ROUNDS <= rounds <= MAX_ROUNDS:
            raise ValueError(f"bcrypt rounds must be {MIN_ROUNDS}-{MAX_ROUNDS}, not {rounds}")
        self._rounds = rounds

    @property
    def max_password_bytes(self) -> int:
        return BCRYPT_MAX_PASSWORD_BYTES

    def hash(self, password: bytes) -> bytes:
        return bcrypt.hashpw(password, bcrypt.gensalt(rounds=self._rounds))

    def verify(self, password: bytes, hashed: bytes) -> bool:
        return bcrypt.checkpw(password, hashed)
