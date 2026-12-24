"""enforce unique normalized category names

Revision ID: 7a3c9e5d1f20
Revises: 668eb0e9ad2b
Create Date: 2026-12-23 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7a3c9e5d1f20'
down_revision: Union[str, Sequence[str], None] = '668eb0e9ad2b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add a case-insensitive unique index after checking existing data."""
    bind = op.get_bind()

    # Stop before changing the schema if existing rows would break the index.
    # The migration transaction rolls back and keeps all category rows intact.
    duplicates = bind.execute(
        sa.text(
            """
            SELECT lower(btrim(name)) AS normalized_name, count(*) AS total
            FROM categories
            GROUP BY lower(btrim(name))
            HAVING count(*) > 1
            ORDER BY normalized_name
            """
        )
    ).fetchall()
    if duplicates:
        details = ", ".join(
            f"{row.normalized_name!r} ({row.total} rows)" for row in duplicates
        )
        raise RuntimeError(
            "Cannot add unique category name index. "
            f"Resolve duplicate category names first: {details}"
        )

    # The normalized unique index replaces the case-sensitive unique constraint.
    op.drop_constraint('uq_categories_name', 'categories', type_='unique')
    op.create_index(
        op.f('ix_categories_name'), 'categories', ['name'], unique=False
    )
    op.create_index(
        'uq_categories_name_normalized',
        'categories',
        [sa.text('lower(btrim(name))')],
        unique=True,
    )


def downgrade() -> None:
    """Restore the case-sensitive unique constraint on category names."""
    op.drop_index('uq_categories_name_normalized', table_name='categories')
    op.drop_index(op.f('ix_categories_name'), table_name='categories')
    op.create_unique_constraint('uq_categories_name', 'categories', ['name'])
