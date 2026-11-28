"""password-hashing: password hashing that does not block an asyncio event loop.

The contract (`contract.py`) is two Protocols — the algorithm and the runner of blocking calls — and the core
(`AsyncPasswordHasher`) depends only on them. Implementations are separate and chosen by the application:
`password_hashing.runners.ExecutorRunner` over an executor it owns, `password_hashing.bcrypt_algorithm.
BcryptAlgorithm` (extra `[bcrypt]`). Nothing here imports the application.

    executor = ThreadPoolExecutor(max_workers=2)               # the application's resource, shut down by it
    hasher = AsyncPasswordHasher(
        algorithm=BcryptAlgorithm(rounds=12), runner=ExecutorRunner(executor), max_concurrent=2
    )
    stored = await hasher.hash("correct horse")
    assert await hasher.verify("correct horse", stored)
"""

from password_hashing.contract import BlockingRunner, HashAlgorithm, PasswordTooLong
from password_hashing.hasher import AsyncPasswordHasher

__all__ = ["AsyncPasswordHasher", "BlockingRunner", "HashAlgorithm", "PasswordTooLong"]
