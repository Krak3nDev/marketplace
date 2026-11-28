"""orders: one row per state of the Order sum type, guarded by CHECK constraints

payment_status / delivery_status duplicated `status` (and could disagree with it);
delivery_address / delivered_at were never written. Fulfilled and cancelled orders get their own
timestamps. Rows written before payments were persisted (PAID without a transaction) get a
synthetic `legacy-<order_id>` transaction so the constraints hold.

Revision ID: 9c3d2f1a7b64
Revises: 5b1e0c7d2a91
Create Date: 2026-11-28 20:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c3d2f1a7b64"
down_revision: Union[str, Sequence[str], None] = "5b1e0c7d2a91"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CHECKS = {
    "paid_has_payment": "(status IN ('PAID', 'FULFILLED')) = (transaction_id IS NOT NULL AND paid_at IS NOT NULL)",
    "fulfilled_has_shipment": "(status = 'FULFILLED') = (shipped_at IS NOT NULL)",
    "tracking_only_when_fulfilled": "status = 'FULFILLED' OR tracking_number IS NULL",
    "cancelled_has_time": "(status = 'CANCELLED') = (cancelled_at IS NOT NULL)",
}


def upgrade() -> None:
    op.add_column("orders", sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(
        """
        UPDATE orders SET
            transaction_id = CASE
                WHEN status IN ('PAID', 'FULFILLED') THEN COALESCE(transaction_id, 'legacy-' || order_id)
            END,
            paid_at = CASE WHEN status IN ('PAID', 'FULFILLED') THEN COALESCE(paid_at, updated_at) END,
            shipped_at = CASE WHEN status = 'FULFILLED' THEN updated_at END,
            tracking_number = CASE WHEN status = 'FULFILLED' THEN tracking_number END,
            cancelled_at = CASE WHEN status = 'CANCELLED' THEN updated_at END
        """
    )
    for name, condition in CHECKS.items():
        op.create_check_constraint(op.f(f"ck_orders_{name}"), "orders", condition)
    op.drop_column("orders", "payment_status")
    op.drop_column("orders", "delivery_status")
    op.drop_column("orders", "delivery_address")
    op.drop_column("orders", "delivered_at")


def downgrade() -> None:
    op.add_column("orders", sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("delivery_address", sa.String(length=512), nullable=True))
    op.add_column(
        "orders",
        sa.Column(
            "delivery_status",
            sa.Enum("PENDING", "SHIPPED", "DELIVERED", "CANCELLED", name="deliverystatus", native_enum=False),
            server_default="PENDING",
            nullable=False,
        ),
    )
    op.add_column(
        "orders",
        sa.Column(
            "payment_status",
            sa.Enum("PENDING", "PAID", "FAILED", "REFUNDED", name="paymentstatus", native_enum=False),
            server_default="PENDING",
            nullable=False,
        ),
    )
    op.execute(
        """
        UPDATE orders SET
            payment_status = CASE WHEN status IN ('PAID', 'FULFILLED') THEN 'PAID' ELSE 'PENDING' END,
            delivery_status = CASE WHEN status = 'FULFILLED' THEN 'SHIPPED' ELSE 'PENDING' END
        """
    )
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_orders_{name}"), "orders", type_="check")
    op.drop_column("orders", "cancelled_at")
    op.drop_column("orders", "shipped_at")
