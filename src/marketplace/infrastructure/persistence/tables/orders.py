from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Table,
    text,
)
from sqlalchemy.orm import relationship

from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.order import (
    TRACKING_NUMBER_MAX_LENGTH,
    TRANSACTION_ID_MAX_LENGTH,
    CancelledOrder,
    DraftOrder,
    FulfilledOrder,
    Order,
    PaidOrder,
    PendingPaymentOrder,
)
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.infrastructure.persistence.tables.base import mapper_registry
from marketplace.infrastructure.persistence.types import MoneyType, QuantityType

orders_table = Table(
    "orders",
    mapper_registry.metadata,
    Column("order_id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.user_id"), nullable=False),
    Column(
        "status",
        Enum(OrderStatus, native_enum=False),
        nullable=False,
        server_default=OrderStatus.DRAFT.name,
    ),
    Column("transaction_id", String(TRANSACTION_ID_MAX_LENGTH), nullable=True, unique=True),
    Column("paid_at", DateTime(timezone=True), nullable=True),
    Column("tracking_number", String(TRACKING_NUMBER_MAX_LENGTH), nullable=True),
    Column("shipped_at", DateTime(timezone=True), nullable=True),
    Column("cancelled_at", DateTime(timezone=True), nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column(
        "updated_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        onupdate=text("CURRENT_TIMESTAMP"),
    ),
    # the database refuses the states the domain types cannot build either
    CheckConstraint(
        "(status IN ('PAID', 'FULFILLED')) = (transaction_id IS NOT NULL AND paid_at IS NOT NULL)",
        name="paid_has_payment",
    ),
    CheckConstraint("(status = 'FULFILLED') = (shipped_at IS NOT NULL)", name="fulfilled_has_shipment"),
    CheckConstraint("status = 'FULFILLED' OR tracking_number IS NULL", name="tracking_only_when_fulfilled"),
    CheckConstraint("(status = 'CANCELLED') = (cancelled_at IS NOT NULL)", name="cancelled_has_time"),
)

order_items_table = Table(
    "order_items",
    mapper_registry.metadata,
    Column(
        "order_id",
        Integer,
        ForeignKey("orders.order_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("product_id", Integer, primary_key=True),
    Column("title", String(255), nullable=False),
    Column("quantity", QuantityType(), nullable=False),
    Column("price_at_purchase", MoneyType(), nullable=False),
    # NULL only on rows written before checkout read the catalog (their price came from the client)
    Column("seller_id", Integer, ForeignKey("seller_profiles.seller_id"), nullable=True, index=True),
)

mapper_registry.map_imperatively(
    OrderItem,
    order_items_table,
    properties={
        "order_id": order_items_table.c.order_id,
    },
)

mapper_registry.map_imperatively(
    Order,
    orders_table,
    polymorphic_on=orders_table.c.status,
    polymorphic_abstract=True,
    # load every state's columns with the row: no lazy loads (they fail under asyncio)
    with_polymorphic="*",
    properties={
        "id": orders_table.c.order_id,
        "user_id": orders_table.c.user_id,
        "items": relationship(
            OrderItem,
            cascade="all, delete-orphan",
            collection_class=list,
            primaryjoin=orders_table.c.order_id == order_items_table.c.order_id,
        ),
    },
    # columns only some states have belong to those states' mappers below
    exclude_properties=["transaction_id", "paid_at", "tracking_number", "shipped_at", "cancelled_at"],
)
_PAYMENT = {"transaction_id": orders_table.c.transaction_id, "paid_at": orders_table.c.paid_at}
_VARIANT_COLUMNS: dict[type[Order], dict[str, Column[object]]] = {
    DraftOrder: {},
    PendingPaymentOrder: {},
    PaidOrder: _PAYMENT,
    FulfilledOrder: {
        **_PAYMENT,
        "tracking_number": orders_table.c.tracking_number,
        "shipped_at": orders_table.c.shipped_at,
    },
    CancelledOrder: {"cancelled_at": orders_table.c.cancelled_at},
}
for _variant, _columns in _VARIANT_COLUMNS.items():
    mapper_registry.map_imperatively(
        _variant, inherits=Order, polymorphic_identity=_variant.STATUS, properties=dict(_columns)
    )
