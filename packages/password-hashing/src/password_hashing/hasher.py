"""The async hasher: the algorithm runs through the injected runner, never on the caller's event loop."""

import asyncio
from functools import partial

from password_hashing.contract import BlockingRunner, HashAlgorithm, PasswordTooLong

__all__ = ["AsyncPasswordHasher"]


class AsyncPasswordHasher:
    """Hashes and checks passwords without blocking the event loop.

    `max_concurrent` bounds how many hashes run at once, whatever the runner's pool size: a hash takes a CPU for
    its whole duration, so more of them at once than there are CPUs only makes each one slower. Callers above the
    bound wait (in the event loop, which stays free for other requests).
    """

    def __init__(self, *, algorithm: HashAlgorithm, runner: BlockingRunner, max_concurrent: int) -> None:
        if max_concurrent < 1:
            raise ValueError(f"max_concurrent must be at least 1, not {max_concurrent}")
        self._algorithm = algorithm
        self._runner = runner
        self._slots = asyncio.Semaphore(max_concurrent)

    async def hash(self, password: str) -> str:
        """The hash to store. Raises PasswordTooLong instead of hashing a truncated password."""
        encoded = password.encode()
        limit = self._algorithm.max_password_bytes
        if len(encoded) > limit:
            raise PasswordTooLong(length=len(encoded), limit=limit)
        async with self._slots:
            hashed = await self._runner.run(partial(self._algorithm.hash, encoded))
        return hashed.decode()

    async def verify(self, password: str, hashed: str) -> bool:
        """True only when the password matches. A password over the limit or an unreadable hash never matches."""
        encoded = password.encode()
        if len(encoded) > self._algorithm.max_password_bytes:
            return False  # it could never have been hashed: hash() refuses it
        async with self._slots:
            try:
                return await self._runner.run(partial(self._algorithm.verify, encoded, hashed.encode()))
            except ValueError:  # a stored value the algorithm cannot read (wrong scheme, damaged)
                return False
