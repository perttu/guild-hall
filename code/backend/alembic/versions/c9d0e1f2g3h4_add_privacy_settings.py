"""add privacy settings

Revision ID: c9d0e1f2g3h4
Revises: b7c8d9e0f1g2
Create Date: 2026-02-11 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'c9d0e1f2g3h4'
down_revision: Union[str, None] = '167370c15fc6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create privacy_settings table
    op.create_table('privacy_settings',
    sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
    sa.Column('profile_public', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('show_on_leaderboard', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_index('idx_privacy_settings_leaderboard', 'privacy_settings', ['show_on_leaderboard'], unique=False)
    op.create_index('idx_privacy_settings_profile', 'privacy_settings', ['profile_public'], unique=False)

    # Create default privacy settings for all existing users
    op.execute("""
        INSERT INTO privacy_settings (user_id, profile_public, show_on_leaderboard, created_at, updated_at)
        SELECT id, true, true, now(), now()
        FROM users
    """)


def downgrade() -> None:
    op.drop_index('idx_privacy_settings_profile', table_name='privacy_settings')
    op.drop_index('idx_privacy_settings_leaderboard', table_name='privacy_settings')
    op.drop_table('privacy_settings')
