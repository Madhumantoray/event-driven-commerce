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
    sa.Enum('ACTIVE', 'CONFIRMED', 'RELEASED', name='reservationstatus').create(op.get_bind())
    op.create_table('inventory',
        sa.Column('product_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('available_quantity', sa.Integer(), nullable=False),
        sa.Column('reserved_quantity', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint('available_quantity >= 0', name='ck_available_non_negative'),
        sa.CheckConstraint('reserved_quantity >= 0', name='ck_reserved_non_negative'),
        sa.PrimaryKeyConstraint('product_id')
    )
    
    op.create_table('inventory_reservations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('order_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('product_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum('ACTIVE', 'CONFIRMED', 'RELEASED', name='reservationstatus'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_inventory_reservations_order_id'), 'inventory_reservations', ['order_id'], unique=False)
    
    op.create_table('processed_events',
        sa.Column('event_id', sa.String(length=255), nullable=False),
        sa.Column('consumer', sa.String(length=100), nullable=False),
        sa.Column('processed_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('event_id', 'consumer')
    )

def downgrade() -> None:
    op.drop_table('processed_events')
    op.drop_table('inventory_reservations')
    op.drop_table('inventory')
    sa.Enum('ACTIVE', 'CONFIRMED', 'RELEASED', name='reservationstatus').drop(op.get_bind())
