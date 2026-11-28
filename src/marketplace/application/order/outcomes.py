from dataclasses import dataclass

__all__ = ["OrderNotFound"]


@dataclass(frozen=True, kw_only=True)
class OrderNotFound:
    """No such order, or not the caller's: both look the same so order ids cannot be probed."""

    order_id: int
