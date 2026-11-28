from abc import abstractmethod
from typing import Protocol

from marketplace.domain.entities.order.order import Order


class OrderRepository(Protocol):
    @abstractmethod
    async def by_id(self, order_id: int, *, for_update: bool = False) -> Order | None: ...

    @abstractmethod
    async def by_transaction_id(self, transaction_id: str) -> Order | None: ...

    @abstractmethod
    def add(self, order: Order) -> None: ...
