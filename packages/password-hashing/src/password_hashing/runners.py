"""BlockingRunner adapters over the standard library's executors. The executor itself is injected, not created."""

import asyncio
from collections.abc import Callable
from concurrent.futures import Executor

__all__ = ["ExecutorRunner"]


class ExecutorRunner:
    """Runs calls on an Executor the caller owns (e.g. a ThreadPoolExecutor: bcrypt releases the GIL while hashing).

    It does not shut the executor down: whoever created it does (the application's DI container).
    """

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def run[T](self, call: Callable[[], T], /) -> T:
        return await asyncio.get_running_loop().run_in_executor(self._executor, call)
