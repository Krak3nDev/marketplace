"""AsyncPasswordHasher against fakes of its two Protocols: what goes through the runner, limits, odd inputs."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field

import pytest
from password_hashing import AsyncPasswordHasher, BlockingRunner, HashAlgorithm, PasswordTooLong


@dataclass
class PrefixAlgorithm:
    """A fake algorithm: the 'hash' is `h:` + the password; `b"!"` is a hash it cannot read."""

    max_password_bytes: int = 16
    calls: list[str] = field(default_factory=list)

    def hash(self, password: bytes) -> bytes:
        self.calls.append("hash")
        return b"h:" + password

    def verify(self, password: bytes, hashed: bytes) -> bool:
        self.calls.append("verify")
        if hashed == b"!":
            raise ValueError("Invalid salt")
        return b"h:" + password == hashed


@dataclass
class CountingRunner:
    """Runs the call inline but counts the calls and how many are in flight at once (it yields to the loop)."""

    runs: int = 0
    in_flight: int = 0
    most_in_flight: int = 0

    async def run[T](self, call: Callable[[], T], /) -> T:
        self.runs += 1
        self.in_flight += 1
        self.most_in_flight = max(self.most_in_flight, self.in_flight)
        try:
            await asyncio.sleep(0.01)
            return call()
        finally:
            self.in_flight -= 1


def _hasher(*, max_concurrent: int = 2) -> tuple[AsyncPasswordHasher, PrefixAlgorithm, CountingRunner]:
    algorithm, runner = PrefixAlgorithm(), CountingRunner()
    return AsyncPasswordHasher(algorithm=algorithm, runner=runner, max_concurrent=max_concurrent), algorithm, runner


def test_the_fakes_satisfy_the_public_protocols() -> None:
    algorithm: HashAlgorithm = PrefixAlgorithm()
    runner: BlockingRunner = CountingRunner()
    assert algorithm.max_password_bytes == 16
    assert runner is not None


@pytest.mark.asyncio
async def test_hash_and_verify_run_through_the_runner() -> None:
    hasher, algorithm, runner = _hasher()

    stored = await hasher.hash("secret")

    assert stored == "h:secret"
    assert await hasher.verify("secret", stored) is True
    assert await hasher.verify("Secret", stored) is False
    assert algorithm.calls == ["hash", "verify", "verify"]
    assert runner.runs == 3  # every algorithm call went through the runner


@pytest.mark.asyncio
async def test_a_password_over_the_limit_is_refused_not_truncated() -> None:
    hasher, algorithm, runner = _hasher()
    longest = "x" * 16

    assert await hasher.hash(longest) == "h:" + longest
    with pytest.raises(PasswordTooLong) as refused:
        await hasher.hash(longest + "y")

    assert (refused.value.length, refused.value.limit) == (17, 16)
    assert "17 bytes" in str(refused.value) and "at most 16" in str(refused.value)
    assert algorithm.calls == ["hash"]  # the long one never reached the algorithm


@pytest.mark.asyncio
async def test_the_limit_counts_utf8_bytes_not_characters() -> None:
    hasher, _, _ = _hasher()

    assert await hasher.hash("ї" * 8) == "h:" + "ї" * 8  # 16 bytes
    with pytest.raises(PasswordTooLong):
        await hasher.hash("ї" * 8 + "a")  # 9 characters, 17 bytes


@pytest.mark.asyncio
async def test_verify_of_a_password_over_the_limit_is_false_without_running_the_algorithm() -> None:
    hasher, algorithm, runner = _hasher()

    assert await hasher.verify("x" * 17, "x" * 17) is False
    assert (algorithm.calls, runner.runs) == ([], 0)


@pytest.mark.asyncio
async def test_verify_of_an_unreadable_hash_is_false() -> None:
    hasher, algorithm, _ = _hasher()

    assert await hasher.verify("secret", "!") is False
    assert algorithm.calls == ["verify"]


@pytest.mark.asyncio
async def test_no_more_hashes_at_once_than_max_concurrent() -> None:
    hasher, _, runner = _hasher(max_concurrent=2)

    await asyncio.gather(*(hasher.hash(f"password{n}") for n in range(6)))

    assert runner.runs == 6
    assert runner.most_in_flight == 2


@pytest.mark.asyncio
async def test_one_slot_runs_them_one_by_one() -> None:
    hasher, _, runner = _hasher(max_concurrent=1)

    assert await asyncio.gather(*(hasher.verify("a", "h:a") for _ in range(4))) == [True] * 4

    assert runner.most_in_flight == 1


@pytest.mark.parametrize("max_concurrent", [0, -1])
def test_max_concurrent_must_be_positive(max_concurrent: int) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        AsyncPasswordHasher(algorithm=PrefixAlgorithm(), runner=CountingRunner(), max_concurrent=max_concurrent)
