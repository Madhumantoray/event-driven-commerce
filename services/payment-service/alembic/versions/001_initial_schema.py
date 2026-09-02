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
    sa.Enum('PENDING', 'SUCCEEDED', 'FAILED', 'TIMED_OUT', name='paymentstatus').create(op.get_bind())
    op.create_table('payments',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('order_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.Enum('PENDING', 'SUCCEEDED', 'FAILED', 'TIMED_OUT', name='paymentstatus'), nullable=False),
        sa.Column('amount', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('provider_ref', sa.String(length=255), nullable=True),
        sa.Column('idempotency_key', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('idempotency_key')
    )
    op.create_index(op.f('ix_payments_order_id'), 'payments', ['order_id'], unique=False)
    
    op.create_table('processed_events',
        sa.Column('event_id', sa.String(length=255), nullable=False),
        sa.Column('consumer', sa.String(length=100), nullable=False),
        sa.Column('processed_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('event_id', 'consumer')
    )

def downgrade() -> None:
    op.drop_table('processed_events')
    op.drop_table('payments')
    sa.Enum('PENDING', 'SUCCEEDED', 'FAILED', 'TIMED_OUT', name='paymentstatus').drop(op.get_bind())
