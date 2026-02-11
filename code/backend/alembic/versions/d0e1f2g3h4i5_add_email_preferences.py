"""add email preferences

Revision ID: d0e1f2g3h4i5
Revises: c9d0e1f2g3h4
Create Date: 2026-02-11 14:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'd0e1f2g3h4i5'
down_revision: Union[str, None] = 'c9d0e1f2g3h4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create email_preferences table
    op.create_table('email_preferences',
    sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
    sa.Column('weekly_progress_enabled', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('per_event_enabled', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_index('idx_email_preferences_weekly', 'email_preferences', ['weekly_progress_enabled'], unique=False)
    op.create_index('idx_email_preferences_per_event', 'email_preferences', ['per_event_enabled'], unique=False)

    # Create default email preferences for all existing users
    op.execute("""
        INSERT INTO email_preferences (user_id, weekly_progress_enabled, per_event_enabled, created_at, updated_at)
        SELECT id, true, true, now(), now()
        FROM users
    """)


def downgrade() -> None:
    op.drop_index('idx_email_preferences_per_event', table_name='email_preferences')
    op.drop_index('idx_email_preferences_weekly', table_name='email_preferences')
    op.drop_table('email_preferences')
