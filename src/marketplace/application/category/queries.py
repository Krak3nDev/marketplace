from dataclasses import dataclass
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.json_shape import json_object
from marketplace.infrastructure.persistence.tables.categories import categories_table

__all__ = ["CategoryView", "GetCategoryQuery", "GetCategoryRequest", "ListCategoriesQuery"]


class CategoryView(TypedDict):
    id: int
    name: str
    parent_category_id: int | None


CATEGORY = json_object(
    shape=CategoryView,
    id=categories_table.c.category_id,
    name=categories_table.c.name,
    parent_category_id=categories_table.c.parent_category_id,
)


@dataclass(frozen=True, kw_only=True)
class GetCategoryRequest:
    category_id: int


class GetCategoryQuery:
    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, *, request: GetCategoryRequest) -> CategoryView | None:
        statement = select(CATEGORY).where(categories_table.c.category_id == request.category_id)
        return (await self._session.scalars(statement)).one_or_none()


class ListCategoriesQuery:
    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self) -> list[CategoryView]:
        statement = select(CATEGORY).order_by(categories_table.c.category_id)
        return list((await self._session.scalars(statement)).all())
