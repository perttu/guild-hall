"""add objectives achievements notifications models

Revision ID: 40f2e1d949fa
Revises: 76128bc72618
Create Date: 2026-02-11 00:44:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '40f2e1d949fa'
down_revision: Union[str, Sequence[str], None] = '76128bc72618'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add icon and description columns to categories table
    op.add_column('categories', sa.Column('icon', sa.String(length=100), nullable=True))
    op.add_column('categories', sa.Column('description', sa.Text(), nullable=True))

    # Create objectives table
    op.create_table(
        'objectives',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('quest_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('evidence_required', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('evidence_type', sa.String(), server_default='text', nullable=False),
        sa.Column('depends_on_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('order', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['depends_on_id'], ['objectives.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['quest_id'], ['quests.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_objectives_quest_id', 'objectives', ['quest_id'])
    op.create_index('idx_objectives_depends_on_id', 'objectives', ['depends_on_id'])

    # Create user_objectives table
    op.create_table(
        'user_objectives',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('objective_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(), server_default='locked', nullable=False),
        sa.Column('evidence', sa.Text(), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('feedback', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['objective_id'], ['objectives.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'objective_id')
    )
    op.create_index('idx_user_objectives_user_id', 'user_objectives', ['user_id'])
    op.create_index('idx_user_objectives_objective_id', 'user_objectives', ['objective_id'])
    op.create_index('idx_user_objectives_status', 'user_objectives', ['status'])

    # Create achievements table
    op.create_table(
        'achievements',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('badge_id', sa.String(length=100), nullable=True),
        sa.Column('criteria', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('rarity', sa.String(), server_default='common', nullable=False),
        sa.Column('points', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )

    # Create user_achievements table
    op.create_table(
        'user_achievements',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('achievement_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('unlocked_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['achievement_id'], ['achievements.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'achievement_id')
    )
    op.create_index('idx_user_achievements_user_id', 'user_achievements', ['user_id'])
    op.create_index('idx_user_achievements_achievement_id', 'user_achievements', ['achievement_id'])

    # Create notifications table
    op.create_table(
        'notifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('type', sa.String(length=100), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('reference_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_notifications_user_id', 'notifications', ['user_id'])
    op.create_index('idx_notifications_type', 'notifications', ['type'])
    op.create_index('idx_notifications_created_at', 'notifications', ['created_at'])


def downgrade() -> None:
    """Downgrade schema."""
    # Drop tables in correct order (respect FK constraints)
    op.drop_index('idx_notifications_created_at', table_name='notifications')
    op.drop_index('idx_notifications_type', table_name='notifications')
    op.drop_index('idx_notifications_user_id', table_name='notifications')
    op.drop_table('notifications')

    op.drop_index('idx_user_achievements_achievement_id', table_name='user_achievements')
    op.drop_index('idx_user_achievements_user_id', table_name='user_achievements')
    op.drop_table('user_achievements')

    op.drop_table('achievements')

    op.drop_index('idx_user_objectives_status', table_name='user_objectives')
    op.drop_index('idx_user_objectives_objective_id', table_name='user_objectives')
    op.drop_index('idx_user_objectives_user_id', table_name='user_objectives')
    op.drop_table('user_objectives')

    op.drop_index('idx_objectives_depends_on_id', table_name='objectives')
    op.drop_index('idx_objectives_quest_id', table_name='objectives')
    op.drop_table('objectives')

    # Remove columns from categories
    op.drop_column('categories', 'description')
    op.drop_column('categories', 'icon')
