"""Does a password hash block the event loop? The loop's lag while four logins hash, before and after the library.

    uv run python perf/loop_lag.py      # result: docs/evidence/task5/loop-lag.md

A ticker asks the loop to run it every 5 ms (a cheap request); how late it runs is the lag every other request
would see. Then two hashes in two threads against one hash alone: equal times mean bcrypt releases the GIL, so a
thread pool (not a process pool) is enough.
"""

import asyncio
import statistics
import time
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version

import bcrypt
from password_hashing import AsyncPasswordHasher
from password_hashing.bcrypt_algorithm import BcryptAlgorithm
from password_hashing.runners import ExecutorRunner

PASSWORD = b"load-test-password"
TICK_S = 0.005
LOGINS = 4


async def _ticker(lags_ms: list[float], stop: asyncio.Event) -> None:
    while not stop.is_set():
        start = time.perf_counter()
        await asyncio.sleep(TICK_S)
        lags_ms.append((time.perf_counter() - start - TICK_S) * 1000)


async def _scenario(name: str, login: Callable[[], Awaitable[None]]) -> None:
    lags_ms: list[float] = []
    stop = asyncio.Event()
    ticker = asyncio.create_task(_ticker(lags_ms, stop))
    start = time.perf_counter()
    await asyncio.gather(*(login() for _ in range(LOGINS)))
    took = time.perf_counter() - start
    stop.set()
    await ticker
    print(f"| {name} | {took:.2f} s | {statistics.median(lags_ms):.1f} / {max(lags_ms):.1f} ms | {len(lags_ms)} |")


async def main() -> None:
    stored = bcrypt.hashpw(PASSWORD, bcrypt.gensalt(rounds=12))

    async def on_the_loop() -> None:  # the code before Task 5: bcrypt called from an async handler
        bcrypt.checkpw(PASSWORD, stored)

    print(f"| {LOGINS} logins at once | took | loop lag p50 / max | ticks served |")
    print("|---|---|---|---|")
    await _scenario("before: bcrypt on the event loop", on_the_loop)
    for threads in (1, 2):
        with ThreadPoolExecutor(max_workers=threads) as executor:
            hasher = AsyncPasswordHasher(
                algorithm=BcryptAlgorithm(rounds=12), runner=ExecutorRunner(executor), max_concurrent=threads
            )

            async def off_the_loop(hasher: AsyncPasswordHasher = hasher) -> None:
                assert await hasher.verify(PASSWORD.decode(), stored.decode())

            await _scenario(f"after: the library, {threads} thread(s)", off_the_loop)

    loop = asyncio.get_running_loop()
    start = time.perf_counter()
    bcrypt.checkpw(PASSWORD, stored)
    one = time.perf_counter() - start
    with ThreadPoolExecutor(max_workers=2) as executor:
        start = time.perf_counter()
        await asyncio.gather(*(loop.run_in_executor(executor, bcrypt.checkpw, PASSWORD, stored) for _ in range(2)))
        two = time.perf_counter() - start
    print(f"\nGIL: one hash {one:.2f} s; two hashes in two threads at once {two:.2f} s (bcrypt {version('bcrypt')})")


if __name__ == "__main__":
    asyncio.run(main())
