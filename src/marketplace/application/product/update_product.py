from dataclasses import dataclass

from marketplace.application.category.outcomes import CategoryNotFound
from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.application.product.outcomes import ProductNotFound
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.entities.product.value_objects import ProductDescription, ProductName, StockQuantity
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.value_objects import DiscountPercent, Money

__all__ = ["ProductUpdated", "UpdateProductCommand", "UpdateProductRequest"]


@dataclass(frozen=True, kw_only=True)
class UpdateProductRequest:
    """A partial update: None leaves a field as it is (a description cannot be cleared this way)."""

    product_id: int
    name: ProductName | None
    description: ProductDescription | None
    price: Money | None
    discount: DiscountPercent | None
    stock_quantity: StockQuantity | None
    category_id: int | None


@dataclass(frozen=True, kw_only=True)
class ProductUpdated:
    product_id: int


class UpdateProductCommand:
    def __init__(
        self,
        *,
        products: ProductRepository,
        sellers: SellerRepository,
        categories: CategoryRepository,
        transaction_manager: TransactionManager,
        id_provider: IdProvider,
    ) -> None:
        self._products = products
        self._sellers = sellers
        self._categories = categories
        self._transaction_manager = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: UpdateProductRequest) -> ProductUpdated | ProductNotFound | CategoryNotFound:
        seller = await self._sellers.by_user_id(await self._id_provider.get_current_user_id())
        product = await self._products.by_id(request.product_id)
        if product is None or seller is None or product.owner_id != seller.id:
            return ProductNotFound(product_id=request.product_id)
        if request.category_id is not None:
            if await self._categories.by_id(request.category_id) is None:
                return CategoryNotFound(category_id=request.category_id)
            product.category_id = request.category_id
        if request.name is not None:
            product.name = request.name
        if request.description is not None:
            product.description = request.description
        if request.price is not None:
            product.price = request.price
        if request.discount is not None:
            product.discount = request.discount
        if request.stock_quantity is not None:
            product.stock_quantity = request.stock_quantity
        await self._transaction_manager.commit()
        return ProductUpdated(product_id=product.id)
