from dataclasses import dataclass
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.json_shape import json_object
from marketplace.domain.value_objects import Money
from marketplace.infrastructure.persistence.tables.products import products_table

__all__ = ["GetProductQuery", "GetProductRequest", "ListProductsQuery", "ListProductsRequest", "ProductView"]


class ProductView(TypedDict):
    id: int
    name: str
    description: str | None
    price: float
    discount: int
    stock_quantity: int
    owner_id: int
    category_id: int
    is_active: bool


PRODUCT = json_object(
    shape=ProductView,
    id=products_table.c.product_id,
    name=products_table.c.name,
    description=products_table.c.description,
    price=products_table.c.price,
    discount=products_table.c.discount,
    stock_quantity=products_table.c.stock_quantity,
    owner_id=products_table.c.owner_id,
    category_id=products_table.c.category_id,
    is_active=products_table.c.is_active,
)


@dataclass(frozen=True, kw_only=True)
class GetProductRequest:
    product_id: int


class GetProductQuery:
    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, *, request: GetProductRequest) -> ProductView | None:
        statement = select(PRODUCT).where(products_table.c.product_id == request.product_id)
        return (await self._session.scalars(statement)).one_or_none()


@dataclass(frozen=True, kw_only=True)
class ListProductsRequest:
    category_id: int | None
    min_price: Money | None
    max_price: Money | None
    limit: int
    offset: int


class ListProductsQuery:
    """Products on sale (archived ones are not listed), in id order."""

    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, *, request: ListProductsRequest) -> list[ProductView]:
        optional = (
            None if request.category_id is None else products_table.c.category_id == request.category_id,
            None if request.min_price is None else products_table.c.price >= request.min_price,
            None if request.max_price is None else products_table.c.price <= request.max_price,
        )
        conditions = [products_table.c.is_active.is_(True), *(each for each in optional if each is not None)]
        statement = (
            select(PRODUCT)
            .where(*conditions)
            .order_by(products_table.c.product_id)
            .limit(request.limit)
            .offset(request.offset)
        )
        return list((await self._session.scalars(statement)).all())
