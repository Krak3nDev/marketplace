"""In-memory versions of the read side: each subclasses the SQL `*Query`, so dishka provides it for the same type.

They read committed rows (like a query outside a write transaction) and build the same TypedDict views.
"""

from datetime import UTC, datetime, timedelta

from marketplace.application.category.queries import (
    CategoryView,
    GetCategoryQuery,
    GetCategoryRequest,
    ListCategoriesQuery,
)
from marketplace.application.common.id_provider import IdProvider
from marketplace.application.order.daily_revenue import DailyRevenueQuery, DailyRevenueRequest, DailyRevenueView
from marketplace.application.order.list_my_orders import ListMyOrdersQuery, MyOrderView
from marketplace.application.order.order_status_stats import OrderStatusStatsQuery, OrderStatusStatsView
from marketplace.application.product.queries import (
    GetProductQuery,
    GetProductRequest,
    ListProductsQuery,
    ListProductsRequest,
    ProductView,
)
from marketplace.application.seller.current_shop import CurrentShopQuery, ShopView
from marketplace.application.seller.queries import (
    GetSellerQuery,
    GetSellerRequest,
    ListSellersQuery,
    ListSellersRequest,
    SellerView,
)
from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import AccessDeniedException
from marketplace.domain.entities.category.category import Category
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.order import AnyOrder, FulfilledOrder, PaidOrder
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.value_objects import Money
from marketplace.infrastructure.memory.store import MemoryStore

__all__ = [
    "MemoryCurrentShopQuery",
    "MemoryDailyRevenueQuery",
    "MemoryGetCategoryQuery",
    "MemoryGetProductQuery",
    "MemoryGetSellerQuery",
    "MemoryListCategoriesQuery",
    "MemoryListMyOrdersQuery",
    "MemoryListProductsQuery",
    "MemoryListSellersQuery",
    "MemoryOrderStatusStatsQuery",
]


def _money(amount: Money) -> float:
    return float(amount.amount)


def _category_view(category: Category) -> CategoryView:
    return CategoryView(id=category.id, name=category.name.value, parent_category_id=category.parent_category_id)


def _seller_view(seller: Seller) -> SellerView:
    return SellerView(
        id=seller.id,
        user_id=seller.user_id,
        store_name=seller.store_name.value,
        contact_info=seller.contact_info.value,
        return_policy=seller.return_policy.value,
        delivery_terms=seller.delivery_terms.value,
        is_active=seller.is_active,
    )


def _product_view(product: Product) -> ProductView:
    return ProductView(
        id=product.id,
        name=product.name.value,
        description=None if product.description is None else product.description.value,
        price=_money(product.price),
        discount=product.discount.value,
        stock_quantity=product.stock_quantity.value,
        owner_id=product.owner_id,
        category_id=product.category_id,
        is_active=product.is_active,
    )


def _sold_by(order: AnyOrder, seller_id: int) -> bool:
    return any(item.seller_id == seller_id for item in order.items)


class MemoryGetCategoryQuery(GetCategoryQuery):
    def __init__(self, *, store: MemoryStore) -> None:
        self._store = store

    async def execute(self, *, request: GetCategoryRequest) -> CategoryView | None:
        category = self._store.categories.get(request.category_id)
        return None if category is None else _category_view(category)


class MemoryListCategoriesQuery(ListCategoriesQuery):
    def __init__(self, *, store: MemoryStore) -> None:
        self._store = store

    async def execute(self) -> list[CategoryView]:
        return [_category_view(category) for _, category in sorted(self._store.categories.items())]


class MemoryGetSellerQuery(GetSellerQuery):
    def __init__(self, *, store: MemoryStore) -> None:
        self._store = store

    async def execute(self, *, request: GetSellerRequest) -> SellerView | None:
        seller = self._store.sellers.get(request.seller_id)
        return None if seller is None else _seller_view(seller)


class MemoryListSellersQuery(ListSellersQuery):
    def __init__(self, *, store: MemoryStore) -> None:
        self._store = store

    async def execute(self, *, request: ListSellersRequest) -> list[SellerView]:
        sellers = [_seller_view(seller) for _, seller in sorted(self._store.sellers.items())]
        return sellers[request.offset : request.offset + request.limit]


class MemoryCurrentShopQuery(CurrentShopQuery):
    def __init__(self, *, store: MemoryStore, id_provider: IdProvider) -> None:
        self._store = store
        self._id_provider = id_provider

    async def execute(self) -> ShopView | None:
        user_id = await self._id_provider.get_current_user_id()
        shop = next((seller for seller in self._store.sellers.values() if seller.user_id == user_id), None)
        return None if shop is None else ShopView(seller_id=shop.id, store_name=shop.store_name.value)


class MemoryGetProductQuery(GetProductQuery):
    def __init__(self, *, store: MemoryStore) -> None:
        self._store = store

    async def execute(self, *, request: GetProductRequest) -> ProductView | None:
        product = self._store.products.get(request.product_id)
        return None if product is None else _product_view(product)


class MemoryListProductsQuery(ListProductsQuery):
    """Same filters as SQL: on sale only, category, list price between min and max, in id order."""

    def __init__(self, *, store: MemoryStore) -> None:
        self._store = store

    async def execute(self, *, request: ListProductsRequest) -> list[ProductView]:
        matching = [
            product
            for _, product in sorted(self._store.products.items())
            if product.is_active
            and (request.category_id is None or product.category_id == request.category_id)
            and (request.min_price is None or product.price >= request.min_price)
            and (request.max_price is None or product.price <= request.max_price)
        ]
        return [_product_view(product) for product in matching[request.offset : request.offset + request.limit]]


class MemoryListMyOrdersQuery(ListMyOrdersQuery):
    def __init__(self, *, store: MemoryStore, id_provider: IdProvider) -> None:
        self._store = store
        self._id_provider = id_provider

    async def execute(self) -> list[MyOrderView]:
        user_id = await self._id_provider.get_current_user_id()
        mine = [order for order in self._store.orders.values() if order.user_id == user_id]
        return [
            MyOrderView(
                id=order.id,
                status=order.STATUS.name,  # stored names, like the SQL view
                created_at=order.created_at.isoformat(),
                updated_at=order.updated_at.isoformat(),
                total_amount=_money(order.total_amount),
                items_count=sum(item.quantity.value for item in order.items),
            )
            for order in sorted(mine, key=lambda order: order.created_at, reverse=True)
        ]


class MemoryOrderStatusStatsQuery(OrderStatusStatsQuery):
    def __init__(self, *, store: MemoryStore, current_shop: CurrentShopQuery) -> None:
        self._store = store
        self._current_shop = current_shop

    async def execute(self) -> OrderStatusStatsView:
        shop = await self._current_shop.execute()
        if shop is None:
            raise AccessDeniedException(code=ErrorCode.APP_NOT_A_SELLER, message="Only sellers see shop statistics")
        sold = [order.STATUS for order in self._store.orders.values() if _sold_by(order, shop["seller_id"])]
        return OrderStatusStatsView(
            DRAFT=sold.count(OrderStatus.DRAFT),
            PENDING_PAYMENT=sold.count(OrderStatus.PENDING_PAYMENT),
            PAID=sold.count(OrderStatus.PAID),
            FULFILLED=sold.count(OrderStatus.FULFILLED),
            CANCELLED=sold.count(OrderStatus.CANCELLED),
        )


class MemoryDailyRevenueQuery(DailyRevenueQuery):
    def __init__(self, *, store: MemoryStore, current_shop: CurrentShopQuery) -> None:
        self._store = store
        self._current_shop = current_shop

    async def execute(self, *, request: DailyRevenueRequest) -> list[DailyRevenueView]:
        shop = await self._current_shop.execute()
        if shop is None:
            raise AccessDeniedException(code=ErrorCode.APP_NOT_A_SELLER, message="Only sellers see shop statistics")
        since = datetime.now(UTC) - timedelta(days=request.days.value)
        revenue: dict[str, Money] = {}
        orders: dict[str, set[int]] = {}
        for order in self._store.orders.values():
            if not isinstance(order, PaidOrder | FulfilledOrder) or order.paid_at < since:
                continue
            day = order.paid_at.astimezone(UTC).date().isoformat()
            for item in order.items:
                if item.seller_id == shop["seller_id"]:
                    revenue[day] = revenue.get(day, Money.zero()) + item.line_total
                    orders.setdefault(day, set()).add(order.id)
        return [
            DailyRevenueView(day=day, revenue=_money(revenue[day]), orders=len(orders[day]))
            for day in sorted(revenue, reverse=True)
        ]
