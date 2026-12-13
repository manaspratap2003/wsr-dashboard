"""Add cached API health and durable pull phases."""
from alembic import op
import sqlalchemy as sa

revision = '92dd316c3e12'
down_revision = '6ecfc93d9d6e'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('source_connections', sa.Column('health_status', sa.String(20), nullable=False, server_default='unknown'))
    op.add_column('source_connections', sa.Column('health_checked_at', sa.String(40), nullable=True))
    op.add_column('source_connections', sa.Column('health_latency_ms', sa.Float(), nullable=True))
    op.add_column('source_connections', sa.Column('health_message', sa.String(200), nullable=True))
    op.add_column('pull_runs', sa.Column('phase', sa.String(20), nullable=False, server_default='fetching'))
    op.alter_column('source_connections', 'health_status', server_default=None)
    op.alter_column('pull_runs', 'phase', server_default=None)


def downgrade():
    op.drop_column('pull_runs', 'phase')
    for column in ['health_message', 'health_latency_ms', 'health_checked_at', 'health_status']:
        op.drop_column('source_connections', column)
