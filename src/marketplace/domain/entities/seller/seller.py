from dataclasses import dataclass, field

from marketplace.domain.entities.seller.value_objects import ShopText, StoreName

__all__ = ["Seller"]


@dataclass(kw_only=True)
class Seller:
    """A user's shop: one per user."""

    id: int = field(init=False)
    user_id: int
    store_name: StoreName
    contact_info: ShopText
    return_policy: ShopText
    delivery_terms: ShopText
    is_active: bool = True
