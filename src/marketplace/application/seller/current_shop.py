from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.json_shape import json_object
from marketplace.infrastructure.persistence.tables.sellers import seller_profiles_table

__all__ = ["CurrentShopQuery", "ShopView"]


class ShopView(TypedDict):
    seller_id: int
    store_name: str


SHOP = json_object(
    shape=ShopView, seller_id=seller_profiles_table.c.seller_id, store_name=seller_profiles_table.c.store_name
)


class CurrentShopQuery:
    """The signed-in user's shop, or None when the user is not a seller."""

    def __init__(self, *, session: AsyncSession, id_provider: IdProvider) -> None:
        self._session = session
        self._id_provider = id_provider

    async def execute(self) -> ShopView | None:
        user_id = await self._id_provider.get_current_user_id()
        statement = select(SHOP).where(seller_profiles_table.c.user_id == user_id)
        return (await self._session.scalars(statement)).one_or_none()
