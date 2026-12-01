from abc import abstractmethod
from typing import Protocol

__all__ = ["TransactionManager", "UniqueViolation"]


class UniqueViolation(Exception):
    """A write was refused because another row already holds its unique key: the check-then-write race was lost.

    Raised by the storage (`TransactionManager.flush()` / `commit()`, or a repository that writes at once) after the
    transaction is rolled back; a command catches it and returns the same outcome its own check would have.
    Carries only the constraint's name, never the value (the database's message repeats it).
    """

    def __init__(self, constraint: str) -> None:
        super().__init__(constraint)
        self.constraint = constraint


class TransactionManager(Protocol):
    @abstractmethod
    async def commit(self) -> None:
        """Raises UniqueViolation (and leaves nothing written) when a unique key is already taken."""
        raise NotImplementedError

    @abstractmethod
    async def flush(self) -> None:
        """Raises UniqueViolation (and rolls the transaction back) when a unique key is already taken."""
        raise NotImplementedError
