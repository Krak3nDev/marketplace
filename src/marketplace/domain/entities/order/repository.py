from typing import Protocol

from marketplace.domain.entities.order.order import AnyOrder, PendingPaymentOrder

__all__ = ["OrderRepository"]


class OrderRepository(Protocol):
    async def by_id(self, order_id: int, *, for_update: bool = False) -> AnyOrder | None: ...

    async def by_transaction_id(self, transaction_id: str) -> AnyOrder | None: ...

    def add(self, order: PendingPaymentOrder) -> None:
        """Store a new order (and its lines)."""
        ...

    async def save(self, order: AnyOrder) -> None:
        """Write a state reached by a transition over the order's row (the ORM cannot change an object's class)."""
        ...
