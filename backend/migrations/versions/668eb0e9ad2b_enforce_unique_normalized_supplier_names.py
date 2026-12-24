"""enforce unique normalized supplier names

Revision ID: 668eb0e9ad2b
Revises: 1b1d6f44b84b
Create Date: 2026-12-18 17:56:44.464915

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '668eb0e9ad2b'
down_revision: Union[str, Sequence[str], None] = '1b1d6f44b84b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add a case-insensitive unique index after checking existing data."""
    bind = op.get_bind()

    # Stop before changing the schema if existing rows would break the index.
    # The migration transaction rolls back and keeps all supplier rows intact.
    duplicates = bind.execute(
        sa.text(
            """
            SELECT lower(btrim(name)) AS normalized_name, count(*) AS total
            FROM suppliers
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
            "Cannot add unique supplier name index. "
            f"Resolve duplicate supplier names first: {details}"
        )

    op.create_index(
        'uq_suppliers_name_normalized',
        'suppliers',
        [sa.text('lower(btrim(name))')],
        unique=True,
    )


def downgrade() -> None:
    """Drop the unique normalized supplier name index."""
    op.drop_index('uq_suppliers_name_normalized', table_name='suppliers')
