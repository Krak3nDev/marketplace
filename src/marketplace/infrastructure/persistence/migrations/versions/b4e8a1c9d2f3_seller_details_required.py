"""seller details are required, like the Seller entity says

contact_info / return_policy / delivery_terms were nullable while the entity required them, so a
NULL row could not be loaded into a valid Seller. Old NULLs become "-".

Revision ID: b4e8a1c9d2f3
Revises: 9c3d2f1a7b64
Create Date: 2026-11-28 22:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4e8a1c9d2f3"
down_revision: Union[str, Sequence[str], None] = "9c3d2f1a7b64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = ("contact_info", "return_policy", "delivery_terms")


def upgrade() -> None:
    for column in COLUMNS:
        op.execute(f"UPDATE seller_profiles SET {column} = '-' WHERE {column} IS NULL OR btrim({column}) = ''")
        op.alter_column("seller_profiles", column, nullable=False)


def downgrade() -> None:
    for column in COLUMNS:
        op.alter_column("seller_profiles", column, nullable=True)
