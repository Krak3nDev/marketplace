from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.infrastructure.persistence.tables.categories import categories_table
from marketplace.infrastructure.persistence.tables.products import products_table

__all__ = ["SQLCategoryRepository"]


class SQLCategoryRepository(CategoryRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def by_id(self, category_id: int) -> Category | None:
        found: Category | None = await self._session.get(Category, category_id)
        return found

    async def ancestor_ids(self, category_id: int) -> list[int]:
        # one recursive statement for the whole chain (it was one SELECT per level: an N+1 over the tree depth);
        # UNION, not UNION ALL, drops a repeated id, so a cycle already stored ends the walk
        parent = categories_table.c.parent_category_id
        chain = select(parent.label("ancestor_id")).where(categories_table.c.category_id == category_id)
        ancestors = chain.cte("ancestors", recursive=True)
        ancestors = ancestors.union(
            select(parent).where(categories_table.c.category_id == ancestors.c.ancestor_id, parent.is_not(None))
        )
        found = await self._session.scalars(select(ancestors.c.ancestor_id).where(ancestors.c.ancestor_id.is_not(None)))
        return list(found.all())

    async def is_in_use(self, category_id: int) -> bool:
        has_products = exists().where(products_table.c.category_id == category_id)
        has_children = exists().where(categories_table.c.parent_category_id == category_id)
        used: bool | None = await self._session.scalar(select(has_products | has_children))
        return bool(used)

    def add(self, category: Category) -> None:
        self._session.add(category)

    async def remove(self, category: Category) -> None:
        await self._session.delete(category)
