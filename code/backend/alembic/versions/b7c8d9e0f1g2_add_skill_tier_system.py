"""add skill tier system

Revision ID: b7c8d9e0f1g2
Revises: a1b2c3d4e5f6
Create Date: 2026-02-11 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b7c8d9e0f1g2'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - add skill_tiers table and user.tier_id."""
    # Create skill_tiers table
    op.create_table(
        'skill_tiers',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('min_points', sa.Integer(), nullable=False),
        sa.Column('icon', sa.String(length=50), nullable=False),
        sa.Column('color', sa.String(length=50), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    op.create_index('idx_skill_tiers_min_points', 'skill_tiers', ['min_points'])
    op.create_index('idx_skill_tiers_name', 'skill_tiers', ['name'], unique=True)

    # Add tier_id column to users table
    op.add_column(
        'users',
        sa.Column('tier_id', postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_foreign_key(
        'fk_users_tier_id_skill_tiers',
        'users',
        'skill_tiers',
        ['tier_id'],
        ['id'],
        ondelete='SET NULL'
    )


def downgrade() -> None:
    """Downgrade schema - remove skill_tiers and user.tier_id."""
    # Drop foreign key and column from users
    op.drop_constraint('fk_users_tier_id_skill_tiers', 'users', type_='foreignkey')
    op.drop_column('users', 'tier_id')

    # Drop skill_tiers table
    op.drop_index('idx_skill_tiers_name', table_name='skill_tiers')
    op.drop_index('idx_skill_tiers_min_points', table_name='skill_tiers')
    op.drop_table('skill_tiers')
