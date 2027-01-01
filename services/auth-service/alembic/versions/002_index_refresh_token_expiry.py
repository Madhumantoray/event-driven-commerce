"""Index refresh_tokens.expires_at

The cleanup sweep deletes expired rows, and without an index that delete is a
sequential scan of the largest table in the service.

Revision ID: 002
Revises: 001
Create Date: 2027-01-01 23:30:00.000000

"""
from alembic import op

# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index('ix_refresh_tokens_expires_at', 'refresh_tokens', ['expires_at'])


def downgrade() -> None:
    op.drop_index('ix_refresh_tokens_expires_at', table_name='refresh_tokens')
