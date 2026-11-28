"""The public contract: what the library needs from its user, as Protocols. It names no implementation."""

from collections.abc import Callable
from typing import Protocol

__all__ = ["BlockingRunner", "HashAlgorithm", "PasswordTooLong"]


class HashAlgorithm(Protocol):
    """A password hash function. Deliberately slow and blocking (CPU-bound): call it only through a BlockingRunner.

    `verify` may raise ValueError for a hash it cannot read; `max_password_bytes` is the longest password (UTF-8)
    it hashes without truncating.
    """

    @property
    def max_password_bytes(self) -> int: ...

    def hash(self, password: bytes) -> bytes: ...

    def verify(self, password: bytes, hashed: bytes) -> bool: ...


class BlockingRunner(Protocol):
    """Runs a blocking call somewhere other than the event loop (a thread or a process pool) and awaits its result.

    The resource behind it (the pool, its size, its shutdown) belongs to the application: it is injected.
    """

    async def run[T](self, call: Callable[[], T], /) -> T: ...


class PasswordTooLong(ValueError):
    """The password is longer than the algorithm hashes without silently cutting it."""

    def __init__(self, *, length: int, limit: int) -> None:
        super().__init__(f"password is {length} bytes, the algorithm takes at most {limit}")
        self.length = length
        self.limit = limit
