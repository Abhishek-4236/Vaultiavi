"""Record actual video processing results without inferring historical steps."""
from alembic import op
import sqlalchemy as sa

revision = '0003_processing_steps'
down_revision = '0002_repair_legacy_jobs'
branch_labels = None
depends_on = None


def upgrade():
    if 'processing_steps' not in {c['name'] for c in sa.inspect(op.get_bind()).get_columns('videos')}:
        op.add_column('videos', sa.Column('processing_steps', sa.JSON(), nullable=True))


def downgrade():
    op.drop_column('videos', 'processing_steps')
