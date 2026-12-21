"""A3: nullable provenance for multi-source search; retain all legacy rows."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('search_events', sa.Column('retrieval_provenance', postgresql.JSONB(none_as_null=True), nullable=True))


def downgrade():
    op.drop_column('search_events', 'retrieval_provenance')
