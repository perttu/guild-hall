"""add user role field

Revision ID: a1b2c3d4e5f6
Revises: 40f2e1d949fa
Create Date: 2026-02-11 09:36:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "40f2e1d949fa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add role column to users table."""
    # Add role column with default value 'user'
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(),
            server_default="user",
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove role column from users table."""
    op.drop_column("users", "role")
