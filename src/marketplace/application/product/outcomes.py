from dataclasses import dataclass

__all__ = ["NotASeller", "ProductNotFound"]


@dataclass(frozen=True, kw_only=True)
class ProductNotFound:
    """No such product, or not the caller's: both look the same, so other sellers' ids cannot be probed."""

    product_id: int


@dataclass(frozen=True, kw_only=True)
class NotASeller:
    """Only users with a seller profile list products."""
