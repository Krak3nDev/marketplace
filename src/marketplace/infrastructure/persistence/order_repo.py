from typing import Final

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapper, class_mapper, selectinload
from sqlalchemy.orm.util import identity_key

from marketplace.domain.entities.order.order import (
    AnyOrder,
    CancelledOrder,
    DraftOrder,
    FulfilledOrder,
    Order,
    PaidOrder,
    PendingPaymentOrder,
)
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.infrastructure.persistence.tables.orders import orders_table
from marketplace.infrastructure.persistence.transaction_manager import unique_keys_checked

__all__ = ["SQLOrderRepository"]

_BASE: Final[Mapper[Order]] = class_mapper(Order)
_STATE_COLUMNS: Final = frozenset(
    column.key
    for mapper in _BASE.self_and_descendants
    if mapper is not _BASE
    for prop in mapper.column_attrs
    if prop.parent is mapper
    for column in prop.columns
)


def _row(order: AnyOrder) -> dict[str, object]:
    """The row a state is stored as, read off the mapping: its status and its own columns, NULL elsewhere."""
    mapper = class_mapper(type(order))
    assert mapper.polymorphic_on is not None
    row: dict[str, object] = dict.fromkeys(_STATE_COLUMNS)
    for prop in mapper.column_attrs:
        for column in prop.columns:
            if column not in mapper.primary_key:
                row[column.key] = getattr(order, prop.key)
    row[mapper.polymorphic_on.key] = mapper.polymorphic_identity  # the status is the class, never a stale attribute
    return row


def _state(order: Order | None) -> AnyOrder | None:
    """Narrow a loaded row to the closed set of states (the mapping only ever loads these)."""
    if order is None or isinstance(
        order, DraftOrder | PendingPaymentOrder | PaidOrder | FulfilledOrder | CancelledOrder
    ):
        return order
    raise TypeError(f"{type(order).__name__} is not a mapped order state")


class SQLOrderRepository(OrderRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def by_id(self, order_id: int, *, for_update: bool = False) -> AnyOrder | None:
        items = _BASE.relationships["items"].class_attribute
        statement = select(Order).options(selectinload(items)).where(orders_table.c.order_id == order_id)
        if for_update:
            statement = statement.with_for_update(of=orders_table)
        return _state((await self._session.scalars(statement)).first())

    async def by_transaction_id(self, transaction_id: str) -> AnyOrder | None:
        statement = select(Order).where(orders_table.c.transaction_id == transaction_id)
        return _state((await self._session.scalars(statement)).first())

    def add(self, order: PendingPaymentOrder) -> None:
        self._session.add(order)

    async def save(self, order: AnyOrder) -> None:
        stale = self._session.identity_map.get(identity_key(Order, order.id))
        if stale is not None:
            self._session.expunge(stale)
        async with unique_keys_checked(self._session):  # a transaction id that another order already holds
            await self._session.execute(
                update(orders_table).where(orders_table.c.order_id == order.id).values(_row(order))
            )
