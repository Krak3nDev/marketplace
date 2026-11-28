from dataclasses import dataclass
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.json_shape import json_object
from marketplace.infrastructure.persistence.tables.sellers import seller_profiles_table

__all__ = ["GetSellerQuery", "GetSellerRequest", "ListSellersQuery", "ListSellersRequest", "SellerView"]


class SellerView(TypedDict):
    id: int
    user_id: int
    store_name: str
    contact_info: str
    return_policy: str
    delivery_terms: str
    is_active: bool


SELLER = json_object(
    shape=SellerView,
    id=seller_profiles_table.c.seller_id,
    user_id=seller_profiles_table.c.user_id,
    store_name=seller_profiles_table.c.store_name,
    contact_info=seller_profiles_table.c.contact_info,
    return_policy=seller_profiles_table.c.return_policy,
    delivery_terms=seller_profiles_table.c.delivery_terms,
    is_active=seller_profiles_table.c.is_active,
)


@dataclass(frozen=True, kw_only=True)
class GetSellerRequest:
    seller_id: int


class GetSellerQuery:
    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, *, request: GetSellerRequest) -> SellerView | None:
        statement = select(SELLER).where(seller_profiles_table.c.seller_id == request.seller_id)
        return (await self._session.scalars(statement)).one_or_none()


@dataclass(frozen=True, kw_only=True)
class ListSellersRequest:
    limit: int
    offset: int


class ListSellersQuery:
    """Shops in id order (a stable page order)."""

    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, *, request: ListSellersRequest) -> list[SellerView]:
        statement = (
            select(SELLER).order_by(seller_profiles_table.c.seller_id).limit(request.limit).offset(request.offset)
        )
        return list((await self._session.scalars(statement)).all())
