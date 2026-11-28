from dataclasses import dataclass

__all__ = ["CategoryNotFound"]


@dataclass(frozen=True, kw_only=True)
class CategoryNotFound:
    category_id: int
