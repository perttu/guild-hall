"""fix_user_quests_schema_add_id_and_deadline

Revision ID: 20d313a968d7
Revises: b7c8d9e0f1g2
Create Date: 2026-02-11 13:11:51.393300

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '20d313a968d7'
down_revision: Union[str, Sequence[str], None] = 'b7c8d9e0f1g2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Upgrade schema.

    Fix user_quests to have UUID id primary key and deadline column.
    """
    # 1. Drop the existing primary key constraint
    op.execute('ALTER TABLE user_quests DROP CONSTRAINT user_quests_pkey')

    # 2. Add the id column (UUID primary key)
    op.add_column(
        'user_quests',
        sa.Column(
            'id',
            postgresql.UUID(as_uuid=True),
            server_default=sa.text('gen_random_uuid()'),
            nullable=False
        )
    )

    # 3. Add the deadline column
    op.add_column(
        'user_quests',
        sa.Column('deadline', sa.DateTime(timezone=True), nullable=True)
    )

    # 4. Set id as the new primary key
    op.create_primary_key('user_quests_pkey', 'user_quests', ['id'])

    # 5. Add unique constraint on (user_id, quest_id) as required by ORM
    # Note: The constraint name matches what SQLAlchemy expects
    op.create_unique_constraint(
        'user_quests_user_id_quest_id_key',
        'user_quests',
        ['user_id', 'quest_id']
    )


def downgrade() -> None:
    """
    Downgrade schema.

    Revert to composite primary key without id or deadline.
    """
    # 1. Drop the unique constraint
    op.drop_constraint(
        'user_quests_user_id_quest_id_key',
        'user_quests',
        type_='unique'
    )

    # 2. Drop the current primary key
    op.drop_constraint(
        'user_quests_pkey',
        'user_quests',
        type_='primary'
    )

    # 3. Drop the new columns
    op.drop_column('user_quests', 'deadline')
    op.drop_column('user_quests', 'id')

    # 4. Restore the original composite primary key
    op.create_primary_key(
        'user_quests_pkey',
        'user_quests',
        ['user_id', 'quest_id']
    )
