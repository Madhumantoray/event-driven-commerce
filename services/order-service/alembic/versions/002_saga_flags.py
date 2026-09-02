"""Add saga flags and processed_events

Revision ID: 002_saga_flags
Revises: 001_initial_schema
Create Date: 2026-08-27 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "002_saga_flags"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("correlation_id", sa.String(length=64), nullable=True))
    op.add_column("orders", sa.Column("cancellation_reason", sa.Text(), nullable=True))
    op.add_column("orders", sa.Column("payment_cleared", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("orders", sa.Column("inventory_reserved", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index("ix_orders_correlation_id", "orders", ["correlation_id"])
    op.create_table(
        "processed_events",
        sa.Column("event_id", sa.String(length=255), nullable=False),
        sa.Column("consumer", sa.String(length=100), nullable=False),
        sa.Column("processed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("event_id", "consumer"),
    )


def downgrade() -> None:
    op.drop_table("processed_events")
    op.drop_index("ix_orders_correlation_id", table_name="orders")
    op.drop_column("orders", "inventory_reserved")
    op.drop_column("orders", "payment_cleared")
    op.drop_column("orders", "cancellation_reason")
    op.drop_column("orders", "correlation_id")
