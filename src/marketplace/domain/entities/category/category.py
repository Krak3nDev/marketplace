from dataclasses import dataclass, field

from marketplace.domain.exceptions import DomainError


@dataclass
class Category:
    id: int = field(init=False)
    name: str
    parent_category_id: int | None

    def rename(self, name: str) -> None:
        if not name:
            raise DomainError("Category name cannot be empty.")
        self.name = name

    def set_parent(self, parent_category_id: int | None) -> None:
        if parent_category_id is not None and parent_category_id == self.id:
            raise DomainError("Category cannot be its own parent.")
        self.parent_category_id = parent_category_id
