"""Store encrypted Azure PATs per signed-in user and workstream."""
from alembic import op
import sqlalchemy as sa
revision = 'bc73583f190a'
down_revision = '92dd316c3e12'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('azure_accounts',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('workstream_id', sa.String(20), nullable=False),
        sa.Column('credential_cipher', sa.Text(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('health_status', sa.String(20), nullable=False),
        sa.Column('checked_at', sa.String(40), nullable=True),
        sa.UniqueConstraint('user_id', 'workstream_id'))
    op.create_index('ix_azure_accounts_user_id', 'azure_accounts', ['user_id'])


def downgrade():
    op.drop_table('azure_accounts')
