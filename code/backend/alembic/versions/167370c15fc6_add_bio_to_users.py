"""add_bio_to_users

Revision ID: 167370c15fc6
Revises: 20d313a968d7
Create Date: 2026-02-11 13:31:59.062101

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '167370c15fc6'
down_revision: Union[str, Sequence[str], None] = '20d313a968d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('users', sa.Column('bio', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'bio')
