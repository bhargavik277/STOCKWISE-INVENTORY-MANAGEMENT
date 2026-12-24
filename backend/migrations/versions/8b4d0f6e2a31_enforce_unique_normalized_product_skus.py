"""enforce unique normalized product skus

Revision ID: 8b4d0f6e2a31
Revises: 7a3c9e5d1f20
Create Date: 2026-12-24 15:56:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b4d0f6e2a31'
down_revision: Union[str, Sequence[str], None] = '7a3c9e5d1f20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add a case- and whitespace-insensitive unique index after checking data."""
    bind = op.get_bind()

    # Stop before changing the schema if existing rows would break the index.
    # The migration transaction rolls back and keeps all product rows intact.
    duplicates = bind.execute(
        sa.text(
            """
            SELECT lower(btrim(sku)) AS normalized_sku, count(*) AS total
            FROM products
            GROUP BY lower(btrim(sku))
            HAVING count(*) > 1
            ORDER BY normalized_sku
            """
        )
    ).fetchall()
    if duplicates:
        details = ", ".join(
            f"{row.normalized_sku!r} ({row.total} rows)" for row in duplicates
        )
        raise RuntimeError(
            "Cannot add unique product SKU index. "
            f"Resolve duplicate product SKUs first: {details}"
        )

    # The normalized unique index replaces the case-sensitive unique constraint.
    op.drop_constraint('uq_products_sku', 'products', type_='unique')
    op.create_index(op.f('ix_products_sku'), 'products', ['sku'], unique=False)
    op.create_index(
        'uq_products_sku_normalized',
        'products',
        [sa.text('lower(btrim(sku))')],
        unique=True,
    )


def downgrade() -> None:
    """Restore the case-sensitive unique constraint on product SKUs."""
    op.drop_index('uq_products_sku_normalized', table_name='products')
    op.drop_index(op.f('ix_products_sku'), table_name='products')
    op.create_unique_constraint('uq_products_sku', 'products', ['sku'])
