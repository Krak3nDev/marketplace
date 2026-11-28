from dataclasses import dataclass

from marketplace.application.category.outcomes import CategoryNotFound
from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.domain.entities.category.value_objects import CategoryName

__all__ = [
    "CategoryCreated",
    "CategoryCycle",
    "CategoryDeleted",
    "CategoryInUse",
    "CategoryUpdated",
    "CreateCategoryCommand",
    "CreateCategoryRequest",
    "DeleteCategoryCommand",
    "DeleteCategoryRequest",
    "UpdateCategoryCommand",
    "UpdateCategoryRequest",
]


@dataclass(frozen=True, kw_only=True)
class CategoryCreated:
    category_id: int


@dataclass(frozen=True, kw_only=True)
class CategoryUpdated:
    category_id: int


@dataclass(frozen=True, kw_only=True)
class CategoryDeleted:
    category_id: int


@dataclass(frozen=True, kw_only=True)
class CategoryCycle:
    """The new parent is the category itself or one of its descendants."""

    category_id: int
    parent_category_id: int


@dataclass(frozen=True, kw_only=True)
class CategoryInUse:
    """It still has products or child categories."""

    category_id: int


@dataclass(frozen=True, kw_only=True)
class CreateCategoryRequest:
    name: CategoryName
    parent_category_id: int | None


class CreateCategoryCommand:
    """Any signed-in user may add a category (there are no admin roles yet)."""

    def __init__(
        self, *, categories: CategoryRepository, transaction_manager: TransactionManager, id_provider: IdProvider
    ) -> None:
        self._categories = categories
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: CreateCategoryRequest) -> CategoryCreated | CategoryNotFound:
        await self._id_provider.get_current_user_id()
        parent_id = request.parent_category_id
        if parent_id is not None and await self._categories.by_id(parent_id) is None:
            return CategoryNotFound(category_id=parent_id)
        category = Category(name=request.name, parent_category_id=parent_id)
        self._categories.add(category)
        await self._transaction_manager.commit()
        return CategoryCreated(category_id=category.id)


@dataclass(frozen=True, kw_only=True)
class UpdateCategoryRequest:
    """None leaves a field as it is; `make_root` detaches the category from its parent."""

    category_id: int
    name: CategoryName | None
    parent_category_id: int | None
    make_root: bool


class UpdateCategoryCommand:
    def __init__(
        self, *, categories: CategoryRepository, transaction_manager: TransactionManager, id_provider: IdProvider
    ) -> None:
        self._categories = categories
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: UpdateCategoryRequest) -> CategoryUpdated | CategoryNotFound | CategoryCycle:
        await self._id_provider.get_current_user_id()
        category = await self._categories.by_id(request.category_id)
        if category is None:
            return CategoryNotFound(category_id=request.category_id)
        parent_id = request.parent_category_id
        if parent_id is not None:
            if await self._categories.by_id(parent_id) is None:
                return CategoryNotFound(category_id=parent_id)
            if parent_id == category.id or category.id in await self._categories.ancestor_ids(parent_id):
                return CategoryCycle(category_id=category.id, parent_category_id=parent_id)
            category.parent_category_id = parent_id
        elif request.make_root:
            category.parent_category_id = None
        if request.name is not None:
            category.name = request.name
        await self._transaction_manager.commit()
        return CategoryUpdated(category_id=category.id)


@dataclass(frozen=True, kw_only=True)
class DeleteCategoryRequest:
    category_id: int


class DeleteCategoryCommand:
    def __init__(
        self, *, categories: CategoryRepository, transaction_manager: TransactionManager, id_provider: IdProvider
    ) -> None:
        self._categories = categories
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: DeleteCategoryRequest) -> CategoryDeleted | CategoryNotFound | CategoryInUse:
        await self._id_provider.get_current_user_id()
        category = await self._categories.by_id(request.category_id)
        if category is None:
            return CategoryNotFound(category_id=request.category_id)
        if await self._categories.is_in_use(category.id):
            return CategoryInUse(category_id=category.id)
        await self._categories.remove(category)
        await self._transaction_manager.commit()
        return CategoryDeleted(category_id=category.id)
