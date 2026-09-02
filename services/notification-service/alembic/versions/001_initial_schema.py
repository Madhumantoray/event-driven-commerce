"""Initial schema
Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-08-26 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    sa.Enum('EMAIL', 'SMS', 'IN_APP', name='notificationtype').create(op.get_bind())
    sa.Enum('PENDING', 'SENT', 'FAILED', name='notificationstatus').create(op.get_bind())
    op.create_table('notifications',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('type', sa.Enum('EMAIL', 'SMS', 'IN_APP', name='notificationtype'), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'SENT', 'FAILED', name='notificationstatus'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('sent_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_notifications_user_id'), 'notifications', ['user_id'], unique=False)
    op.create_index('ix_notifications_user_status', 'notifications', ['user_id', 'status'], unique=False)
    
    op.create_table('processed_events',
        sa.Column('event_id', sa.String(length=255), nullable=False),
        sa.Column('consumer', sa.String(length=100), nullable=False),
        sa.Column('processed_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('event_id', 'consumer')
    )

def downgrade() -> None:
    op.drop_table('processed_events')
    op.drop_index('ix_notifications_user_status', table_name='notifications')
    op.drop_index(op.f('ix_notifications_user_id'), table_name='notifications')
    op.drop_table('notifications')
    sa.Enum('EMAIL', 'SMS', 'IN_APP', name='notificationtype').drop(op.get_bind())
    sa.Enum('PENDING', 'SENT', 'FAILED', name='notificationstatus').drop(op.get_bind())
