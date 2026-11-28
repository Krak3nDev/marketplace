from dataclasses import dataclass

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.application.product.outcomes import ProductNotFound
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.entities.seller.repository import SellerRepository

__all__ = ["ArchiveProductCommand", "ArchiveProductRequest", "ProductArchived"]


@dataclass(frozen=True, kw_only=True)
class ArchiveProductRequest:
    product_id: int


@dataclass(frozen=True, kw_only=True)
class ProductArchived:
    product_id: int


class ArchiveProductCommand:
    """Withdraw a product from sale (orders keep referring to it, so it is not deleted)."""

    def __init__(
        self,
        *,
        products: ProductRepository,
        sellers: SellerRepository,
        transaction_manager: TransactionManager,
        id_provider: IdProvider,
    ) -> None:
        self._products = products
        self._sellers = sellers
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: ArchiveProductRequest) -> ProductArchived | ProductNotFound:
        seller = await self._sellers.by_user_id(await self._id_provider.get_current_user_id())
        product = await self._products.by_id(request.product_id)
        if product is None or seller is None or product.owner_id != seller.id:
            return ProductNotFound(product_id=request.product_id)
        product.archive()
        await self._transaction_manager.commit()
        return ProductArchived(product_id=product.id)
