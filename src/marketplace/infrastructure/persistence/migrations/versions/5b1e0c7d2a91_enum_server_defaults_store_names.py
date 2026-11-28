"""enum server defaults store names, like the ORM does

Enum(native_enum=False) stores member *names* (DRAFT); the defaults wrote *values* (draft),
so a row created by the default could not be loaded (LookupError).

Revision ID: 5b1e0c7d2a91
Revises: 37d254e73805
Create Date: 2026-11-28 18:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5b1e0c7d2a91"
down_revision: Union[str, Sequence[str], None] = "37d254e73805"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (
    ("status", "DRAFT", "draft"),
    ("payment_status", "PENDING", "pending"),
    ("delivery_status", "PENDING", "pending"),
)


def upgrade() -> None:
    for column, name, _ in COLUMNS:
        op.alter_column("orders", column, server_default=name)
        op.execute(f"UPDATE orders SET {column} = upper({column}) WHERE {column} <> upper({column})")


def downgrade() -> None:
    for column, _, value in COLUMNS:
        op.alter_column("orders", column, server_default=value)
