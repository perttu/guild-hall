"""add core models user quest user_quest

Revision ID: 76128bc72618
Revises: 6b2ecef05520
Create Date: 2026-02-11 00:30:56.315932

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '76128bc72618'
down_revision: Union[str, Sequence[str], None] = '6b2ecef05520'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create enum types
    op.execute("CREATE TYPE quest_difficulty AS ENUM ('easy', 'medium', 'hard')")
    op.execute("CREATE TYPE quest_status AS ENUM ('draft', 'published', 'archived')")
    op.execute("CREATE TYPE user_quest_status AS ENUM ('accepted', 'in_progress', 'completed', 'abandoned')")

    # Create categories table (minimal implementation for FK constraint)
    op.create_table(
        'categories',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )

    # Create users table
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('hashed_password', sa.String(), nullable=False),
        sa.Column('display_name', sa.String(), nullable=True),
        sa.Column('avatar_url', sa.String(), nullable=True),
        sa.Column('points', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email')
    )
    op.create_index('idx_users_email', 'users', ['email'], unique=True)
    op.create_index('idx_users_points', 'users', ['points'])

    # Create quests table
    op.create_table(
        'quests',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('points', sa.Integer(), server_default='0', nullable=False),
        sa.Column('difficulty', postgresql.ENUM('easy', 'medium', 'hard', name='quest_difficulty', create_type=False), server_default='medium', nullable=False),
        sa.Column('status', postgresql.ENUM('draft', 'published', 'archived', name='quest_status', create_type=False), server_default='draft', nullable=False),
        sa.Column('category_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('acceptance_deadline', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completion_days', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )

    # Create user_quests table with composite primary key
    op.create_table(
        'user_quests',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('quest_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', postgresql.ENUM('accepted', 'in_progress', 'completed', 'abandoned', name='user_quest_status', create_type=False), server_default='accepted', nullable=False),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('abandoned_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['quest_id'], ['quests.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'quest_id')
    )
    op.create_index('idx_user_quests_quest_id', 'user_quests', ['quest_id'])
    op.create_index('idx_user_quests_status', 'user_quests', ['status'])
    op.create_index('idx_user_quests_user_id', 'user_quests', ['user_id'])


def downgrade() -> None:
    """Downgrade schema."""
    # Drop tables in correct order (respect FK constraints)
    op.drop_index('idx_user_quests_user_id', table_name='user_quests')
    op.drop_index('idx_user_quests_status', table_name='user_quests')
    op.drop_index('idx_user_quests_quest_id', table_name='user_quests')
    op.drop_table('user_quests')
    op.drop_table('quests')
    op.drop_index('idx_users_points', table_name='users')
    op.drop_index('idx_users_email', table_name='users')
    op.drop_table('users')
    op.drop_table('categories')

    # Drop enum types
    op.execute('DROP TYPE user_quest_status')
    op.execute('DROP TYPE quest_status')
    op.execute('DROP TYPE quest_difficulty')
