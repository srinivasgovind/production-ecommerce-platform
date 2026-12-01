"""index FK columns

Revision ID: 98a9dc2aa545
Revises: 'c11a4a824c56'
Create Date: 2026-11-30 17:46:48.006504
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Revision chain: each migration points to the one before it (like a git parent).
revision: str = "98a9dc2aa545"
down_revision: str | Sequence[str] | None = "c11a4a824c56"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Indexes on live tables (ADR 0004, rule 3):
# - CONCURRENTLY builds the index while reads AND writes continue (a plain CREATE INDEX
#   blocks writes for the whole build). It can't run inside a transaction: autocommit_block.
# - A failed concurrent build leaves an INVALID index behind, so drop-if-exists first:
#   rerunning `alembic upgrade head` then always starts clean.
# - No short lock_timeout here: CONCURRENTLY waits for older transactions to finish (a lock
#   wait), and its own lock doesn't block reads or writes, so there's no queue to protect.

INDEXES = [  # (index name, table, column)
    ("ix_products_category_id", "products", "category_id"),
    ("ix_variants_product_id", "variants", "product_id"),
]


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for name, table, column in INDEXES:
            op.drop_index(name, table_name=table, postgresql_concurrently=True, if_exists=True)
            op.create_index(name, table, [column], postgresql_concurrently=True)


def downgrade() -> None:
    with op.get_context().autocommit_block():
        for name, table, _ in reversed(INDEXES):
            op.drop_index(name, table_name=table, postgresql_concurrently=True, if_exists=True)
