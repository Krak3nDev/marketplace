from dataclasses import dataclass

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import TransactionManager, UniqueViolation
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.entities.seller.value_objects import ShopText, StoreName

__all__ = [
    "AlreadyASeller",
    "OpenShopCommand",
    "OpenShopRequest",
    "SellerNotFound",
    "ShopOpened",
    "ShopUpdated",
    "UpdateShopCommand",
    "UpdateShopRequest",
]


@dataclass(frozen=True, kw_only=True)
class ShopOpened:
    seller_id: int


@dataclass(frozen=True, kw_only=True)
class AlreadyASeller:
    seller_id: int


@dataclass(frozen=True, kw_only=True)
class ShopUpdated:
    seller_id: int


@dataclass(frozen=True, kw_only=True)
class SellerNotFound:
    """No such shop, or not the caller's: both look the same."""

    seller_id: int


@dataclass(frozen=True, kw_only=True)
class OpenShopRequest:
    store_name: StoreName
    contact_info: ShopText
    return_policy: ShopText
    delivery_terms: ShopText


class OpenShopCommand:
    """The signed-in user opens their own shop (the user is never taken from the request body)."""

    def __init__(
        self, *, sellers: SellerRepository, transaction_manager: TransactionManager, id_provider: IdProvider
    ) -> None:
        self._sellers = sellers
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: OpenShopRequest) -> ShopOpened | AlreadyASeller:
        user_id = await self._id_provider.get_current_user_id()
        existing = await self._sellers.by_user_id(user_id)
        if existing is not None:
            return AlreadyASeller(seller_id=existing.id)
        seller = Seller(
            user_id=user_id,
            store_name=request.store_name,
            contact_info=request.contact_info,
            return_policy=request.return_policy,
            delivery_terms=request.delivery_terms,
        )
        self._sellers.add(seller)
        try:
            await self._transaction_manager.commit()
        except UniqueViolation:
            # a parallel request of the same user opened a shop after our check: answer with that shop
            winner = await self._sellers.by_user_id(user_id)
            if winner is None:
                raise
            return AlreadyASeller(seller_id=winner.id)
        return ShopOpened(seller_id=seller.id)


@dataclass(frozen=True, kw_only=True)
class UpdateShopRequest:
    """A partial update: None leaves a field as it is."""

    seller_id: int
    store_name: StoreName | None
    contact_info: ShopText | None
    return_policy: ShopText | None
    delivery_terms: ShopText | None


class UpdateShopCommand:
    def __init__(
        self, *, sellers: SellerRepository, transaction_manager: TransactionManager, id_provider: IdProvider
    ) -> None:
        self._sellers = sellers
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: UpdateShopRequest) -> ShopUpdated | SellerNotFound:
        user_id = await self._id_provider.get_current_user_id()
        seller = await self._sellers.by_id(request.seller_id)
        if seller is None or seller.user_id != user_id:
            return SellerNotFound(seller_id=request.seller_id)
        if request.store_name is not None:
            seller.store_name = request.store_name
        if request.contact_info is not None:
            seller.contact_info = request.contact_info
        if request.return_policy is not None:
            seller.return_policy = request.return_policy
        if request.delivery_terms is not None:
            seller.delivery_terms = request.delivery_terms
        await self._transaction_manager.commit()
        return ShopUpdated(seller_id=seller.id)
