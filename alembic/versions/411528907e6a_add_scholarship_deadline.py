"""add scholarship deadline

Revision ID: 411528907e6a
Revises: efea19b99369
Create Date: 2026-10-06 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '411528907e6a'
down_revision: Union[str, Sequence[str], None] = 'efea19b99369'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('scholarships', sa.Column('deadline', sa.Date(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('scholarships', 'deadline')
