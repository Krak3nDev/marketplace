from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Table,
    func,
)

from marketplace.domain.entities.product.product import Product
from marketplace.infrastructure.persistence.tables.base import mapper_registry
from marketplace.infrastructure.persistence.types import (
    DiscountPercentType,
    MoneyType,
    ProductDescriptionType,
    ProductNameType,
    StockQuantityType,
)

products_table = Table(
    "products",
    mapper_registry.metadata,
    Column("product_id", Integer, primary_key=True, autoincrement=True),
    Column("name", ProductNameType(), nullable=False),
    Column("description", ProductDescriptionType(), nullable=True),
    Column("price", MoneyType(), nullable=False),
    Column("discount", DiscountPercentType(), nullable=False),
    Column("stock_quantity", StockQuantityType(), nullable=False),
    Column(
        "owner_id",
        Integer,
        ForeignKey("seller_profiles.seller_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "category_id",
        Integer,
        ForeignKey("categories.category_id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("created_at", DateTime, nullable=False, server_default=func.now()),
    Column(
        "updated_at",
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    ),
    Column("is_active", Boolean, nullable=False, default=True),
    CheckConstraint("name <> ''", name="ch_products_name"),
    CheckConstraint("price >= 0", name="ch_products_price"),
    CheckConstraint("discount BETWEEN 0 AND 100", name="ch_products_discount"),
    CheckConstraint("stock_quantity >= 0", name="ch_products_stock_quantity"),
)

mapper_registry.map_imperatively(
    Product,
    products_table,
    properties={
        "id": products_table.c.product_id,
        "name": products_table.c.name,
        "description": products_table.c.description,
        "price": products_table.c.price,
        "discount": products_table.c.discount,
        "stock_quantity": products_table.c.stock_quantity,
        "owner_id": products_table.c.owner_id,
        "category_id": products_table.c.category_id,
        "is_active": products_table.c.is_active,
    },
)
