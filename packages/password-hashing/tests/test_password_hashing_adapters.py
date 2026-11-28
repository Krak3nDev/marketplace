"""The shipped implementations: ExecutorRunner keeps the event loop free; BcryptAlgorithm round-trips."""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import bcrypt
import pytest
from password_hashing import AsyncPasswordHasher, PasswordTooLong
from password_hashing.bcrypt_algorithm import BCRYPT_MAX_PASSWORD_BYTES, BcryptAlgorithm
from password_hashing.runners import ExecutorRunner


class SleepingAlgorithm:
    """Blocks its thread for 0.2 s, like a real hash does, and records which thread ran it."""

    max_password_bytes = 72

    def __init__(self) -> None:
        self.threads: list[str] = []

    def hash(self, password: bytes) -> bytes:
        self.threads.append(threading.current_thread().name)
        time.sleep(0.2)
        return password

    def verify(self, password: bytes, hashed: bytes) -> bool:
        return password == hashed


@pytest.mark.asyncio
async def test_the_event_loop_keeps_running_while_a_hash_is_computed() -> None:
    algorithm = SleepingAlgorithm()
    ticks = 0

    async def ticker() -> None:
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1

    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="hashing") as executor:
        hasher = AsyncPasswordHasher(algorithm=algorithm, runner=ExecutorRunner(executor), max_concurrent=1)
        ticking = asyncio.create_task(ticker())
        await hasher.hash("password")
        ticking.cancel()

    assert algorithm.threads == ["hashing_0"]  # not the event loop's thread
    assert ticks >= 10  # ~20 ticks fit in 0.2 s; an inline hash would allow none


@pytest.mark.asyncio
async def test_the_runner_leaves_the_executor_to_its_owner() -> None:
    executor = ThreadPoolExecutor(max_workers=1)
    runner = ExecutorRunner(executor)

    assert await runner.run(lambda: 41 + 1) == 42
    assert executor.submit(lambda: "still open").result() == "still open"  # not shut down by the runner
    executor.shutdown()


@pytest.mark.asyncio
async def test_bcrypt_round_trip_and_wrong_password() -> None:
    with ThreadPoolExecutor(max_workers=1) as executor:
        hasher = AsyncPasswordHasher(
            algorithm=BcryptAlgorithm(rounds=4), runner=ExecutorRunner(executor), max_concurrent=1
        )
        stored = await hasher.hash("correct horse")

        assert stored.startswith("$2b$04$") and "correct horse" not in stored
        assert await hasher.verify("correct horse", stored) is True
        assert await hasher.verify("correct hors", stored) is False
        assert await hasher.verify("correct horse", "not-a-bcrypt-hash") is False


@pytest.mark.asyncio
async def test_bcrypt_takes_72_bytes_and_refuses_73() -> None:
    with ThreadPoolExecutor(max_workers=1) as executor:
        hasher = AsyncPasswordHasher(
            algorithm=BcryptAlgorithm(rounds=4), runner=ExecutorRunner(executor), max_concurrent=1
        )
        longest = "p" * BCRYPT_MAX_PASSWORD_BYTES
        assert await hasher.verify(longest, await hasher.hash(longest)) is True
        with pytest.raises(PasswordTooLong):
            await hasher.hash(longest + "p")
        assert await hasher.verify(longest + "p", await hasher.hash(longest)) is False


def test_bcrypt_rejects_more_than_72_bytes_itself() -> None:
    """Why the limit exists: bcrypt>=5 raises on a longer password instead of truncating it."""
    with pytest.raises(ValueError, match="72 bytes"):
        bcrypt.hashpw(b"p" * (BCRYPT_MAX_PASSWORD_BYTES + 1), bcrypt.gensalt(rounds=4))


def test_bcrypt_cost_is_the_configured_one() -> None:
    assert BcryptAlgorithm(rounds=5).hash(b"password").startswith(b"$2b$05$")
    assert BcryptAlgorithm().hash(b"password").startswith(b"$2b$12$")  # bcrypt's default cost


@pytest.mark.parametrize("rounds", [3, 32])
def test_bcrypt_rounds_out_of_range(rounds: int) -> None:
    with pytest.raises(ValueError, match="rounds must be 4-31"):
        BcryptAlgorithm(rounds=rounds)
