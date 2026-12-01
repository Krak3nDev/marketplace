"""The static-data prototype's storage: every table is a dict in this process (no database, lost on restart)."""

import asyncio
import copy
import logging
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from marketplace.application.common.transaction_manager import UniqueViolation
from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.order.order import AnyOrder, FulfilledOrder, PaidOrder
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.entities.session import Session
from marketplace.domain.entities.user.user import User

__all__ = ["MemoryStore", "MemoryUnitOfWork", "Rows"]

logger = logging.getLogger("marketplace.memory")


@dataclass
class MemoryStore:
    """Committed rows of every table. One per process (dishka APP scope)."""

    users: dict[int, User] = field(default_factory=dict)
    sessions: dict[str, Session] = field(default_factory=dict)
    sellers: dict[int, Seller] = field(default_factory=dict)
    categories: dict[int, Category] = field(default_factory=dict)
    products: dict[int, Product] = field(default_factory=dict)
    orders: dict[int, AnyOrder] = field(default_factory=dict)
    # stands in for the row locks of `SELECT ... FOR UPDATE`: one writer that locks at a time
    write_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_ids: Counter[str] = field(default_factory=Counter)

    def next_id(self, table: str) -> int:
        """Like a sequence: an id is used up even if the request that took it never commits."""
        self.last_ids[table] += 1
        return self.last_ids[table]


class Rows[K, E]:
    """One table as one request sees it: private copies of committed rows plus its own changes.

    Nothing reaches the store before `commit()`; a request that fails or only reads leaves it as it was,
    like a rolled-back transaction. Only rows that differ from what was read are written back.
    """

    def __init__(self, committed: dict[K, E], *, unique: Mapping[str, Callable[[E], object]] | None = None) -> None:
        self._committed = committed
        # the table's unique constraints: name -> the row's key (None: the row holds no key)
        self._unique = unique or {}
        self._read: dict[K, E] = {}
        self._rows: dict[K, E] = {}
        self._removed: set[K] = set()

    def get(self, key: K, *, fresh: bool = False) -> E | None:
        """`fresh` re-reads a row this request has not changed (it was read before a lock was taken)."""
        if key in self._removed:
            return None
        if key in self._rows and not (fresh and self._is_unchanged(key)):
            return self._rows[key]
        row = self._committed.get(key)
        if row is None:
            return None
        self._read[key] = copy.deepcopy(row)
        self._rows[key] = copy.deepcopy(row)
        return self._rows[key]

    def find(self, matches: Callable[[E], bool]) -> list[E]:
        keys = [*self._committed, *(key for key in self._rows if key not in self._committed)]
        return [row for row in (self.get(key) for key in keys) if row is not None and matches(row)]

    def put(self, key: K, row: E) -> None:
        self._removed.discard(key)
        self._rows[key] = row

    def remove(self, key: K) -> None:
        self._rows.pop(key, None)
        self._removed.add(key)

    def write_now(self, key: K) -> None:
        """Store this row at once, outside the request's commit (a statement in its own short transaction)."""
        if key in self._rows:
            self._committed[key] = copy.deepcopy(self._rows[key])
            self._read[key] = copy.deepcopy(self._rows[key])

    def changed_count(self) -> int:
        return len(self._changed())

    def taken_unique_key(self) -> str | None:
        """The constraint a changed row would break: another committed row holds its key (like a unique index)."""
        written = [key for key in self._changed() if key not in self._removed]
        for constraint, key_of in self._unique.items():
            for key in written:
                value = key_of(self._rows[key])
                if value is None:
                    continue
                for other, row in self._committed.items():
                    if other != key and other not in self._removed and key_of(self._rows.get(other, row)) == value:
                        return constraint
        return None

    def commit(self) -> int:
        changed = self._changed()
        for key in changed:
            if key in self._removed:
                self._committed.pop(key, None)
            else:
                self._committed[key] = self._rows[key]
        self.discard()
        return len(changed)

    def discard(self) -> None:
        self._read.clear()
        self._rows.clear()
        self._removed.clear()

    def _changed(self) -> list[K]:
        return [*(key for key in self._rows if not self._is_unchanged(key)), *self._removed]

    def _is_unchanged(self, key: K) -> bool:
        return key in self._read and self._rows[key] == self._read[key]


class _Table(Protocol):
    def taken_unique_key(self) -> str | None: ...

    def commit(self) -> int: ...

    def discard(self) -> None: ...

    def changed_count(self) -> int: ...


class MemoryUnitOfWork:
    """One request's view of the store (dishka REQUEST scope); `commit()` applies it in one step."""

    def __init__(self, store: MemoryStore) -> None:
        self.store = store
        # the database's unique constraints (tables/*.py), so a lost check-then-write race is refused here too
        self.users = Rows(store.users, unique={"uq_users_email": lambda user: user.email})
        self.sessions = Rows(store.sessions)
        self.sellers = Rows(store.sellers, unique={"uq_seller_profiles_user_id": lambda seller: seller.user_id})
        self.categories = Rows(store.categories)
        self.products = Rows(store.products)
        self.orders = Rows(store.orders, unique={"uq_orders_transaction_id": _transaction_id})
        self._holds_lock = False

    async def lock(self) -> None:
        """Held until commit or the end of the request, like row locks until the end of a transaction."""
        if not self._holds_lock:
            await self.store.write_lock.acquire()
            self._holds_lock = True

    def commit(self) -> None:
        """Raises UniqueViolation and writes nothing (the request's changes are dropped) when a key is taken."""
        # no await inside: in one event loop the whole commit is checked and applied at once
        for table in self._tables():
            constraint = table.taken_unique_key()
            if constraint is not None:
                self.close()
                raise UniqueViolation(constraint)
        written = sum(table.commit() for table in self._tables())
        logger.debug("memory COMMIT (%d row(s) written)", written)
        self._release()

    def close(self) -> None:
        dropped = sum(table.changed_count() for table in self._tables())
        for table in self._tables():
            table.discard()
        if dropped:
            logger.debug("memory ROLLBACK (%d uncommitted row(s) dropped)", dropped)
        self._release()

    def _tables(self) -> tuple[_Table, ...]:
        return (self.users, self.sessions, self.sellers, self.categories, self.products, self.orders)

    def _release(self) -> None:
        if self._holds_lock:
            self._holds_lock = False
            self.store.write_lock.release()


def _transaction_id(order: AnyOrder) -> str | None:
    return order.transaction_id if isinstance(order, PaidOrder | FulfilledOrder) else None
