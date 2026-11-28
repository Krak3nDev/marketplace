from abc import abstractmethod
from typing import Protocol

from marketplace.domain.entities.order.order import Order


class OrderRepository(Protocol):
    @abstractmethod
    async def by_id(self, order_id: int) -> Order | None: ...

    @abstractmethod
    def add(self, order: Order) -> None: ...
