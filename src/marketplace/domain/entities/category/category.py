from dataclasses import dataclass, field

from marketplace.domain.entities.category.value_objects import CategoryName

__all__ = ["Category"]


@dataclass(kw_only=True)
class Category:
    id: int = field(init=False)
    name: CategoryName
    parent_category_id: int | None
