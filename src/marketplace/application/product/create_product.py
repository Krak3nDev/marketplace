from dataclasses import dataclass

from marketplace.application.category.outcomes import CategoryNotFound
from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.application.product.outcomes import NotASeller
from marketplace.domain.entities.category.repository import CategoryRepository
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.entities.product.value_objects import ProductDescription, ProductName, StockQuantity
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.value_objects import DiscountPercent, Money

__all__ = ["CreateProductCommand", "CreateProductRequest", "ProductCreated"]


@dataclass(frozen=True, kw_only=True)
class CreateProductRequest:
    name: ProductName
    description: ProductDescription | None
    price: Money
    discount: DiscountPercent
    stock_quantity: StockQuantity
    category_id: int


@dataclass(frozen=True, kw_only=True)
class ProductCreated:
    product_id: int


class CreateProductCommand:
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

    async def execute(self, *, request: CreateProductRequest) -> ProductCreated | NotASeller | CategoryNotFound:
        seller = await self._sellers.by_user_id(await self._id_provider.get_current_user_id())
        if seller is None:
            return NotASeller()
        if await self._categories.by_id(request.category_id) is None:
            return CategoryNotFound(category_id=request.category_id)
        product = Product(
            name=request.name,
            description=request.description,
            price=request.price,
            discount=request.discount,
            stock_quantity=request.stock_quantity,
            owner_id=seller.id,
            category_id=request.category_id,
        )
        self._products.add(product)
        await self._transaction_manager.commit()
        return ProductCreated(product_id=product.id)
