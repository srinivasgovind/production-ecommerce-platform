"""explicit FK delete rules

Revision ID: c11a4a824c56
Revises: '173cacdc9df2'
Create Date: 2026-11-30 17:18:58.178581
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Revision chain: each migration points to the one before it (like a git parent).
revision: str = "c11a4a824c56"
down_revision: str | Sequence[str] | None = "173cacdc9df2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Changing a foreign key on a live table, safely:
# - lock_timeout: if a long transaction holds the table, fail in 3 s instead of queueing.
#   (A queued ALTER blocks every query that arrives after it: a self-made outage.)
# - NOT VALID: add the new FK without scanning existing rows while the table is locked.
# - VALIDATE afterwards, in its own transaction: scans rows with a light lock that
#   doesn't block reads or writes.
# - If this fails after the first commit, the swapped FKs stay (NOT VALID) while
#   alembic_version still shows the old revision: just rerun `alembic upgrade head`
#   (drop + re-add is repeatable).

PRODUCTS_FK = "fk_products_category_id_categories"
VARIANTS_FK = "fk_variants_product_id_products"


def _swap_fk(table: str, name: str, column: str, target: str, on_delete: str) -> None:
    op.drop_constraint(name, table, type_="foreignkey")
    op.create_foreign_key(
        name, table, target, [column], ["id"], ondelete=on_delete, postgresql_not_valid=True
    )


def _validate(table: str, name: str) -> None:
    with op.get_context().autocommit_block():  # commit what came before, run on its own
        # SET LOCAL ended with the previous transaction: set the guard again for this one.
        op.execute("SET lock_timeout = '3s'")
        op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT {name}")
        op.execute("RESET lock_timeout")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '3s'")
    _swap_fk("products", PRODUCTS_FK, "category_id", "categories", "RESTRICT")
    _swap_fk("variants", VARIANTS_FK, "product_id", "products", "CASCADE")
    _validate("products", PRODUCTS_FK)
    _validate("variants", VARIANTS_FK)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '3s'")
    _swap_fk("variants", VARIANTS_FK, "product_id", "products", "NO ACTION")
    _swap_fk("products", PRODUCTS_FK, "category_id", "categories", "NO ACTION")
    _validate("variants", VARIANTS_FK)
    _validate("products", PRODUCTS_FK)
