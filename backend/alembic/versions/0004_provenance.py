"""Add optional provenance and transcript-first intake settings."""
from alembic import op
import sqlalchemy as sa

revision = '0004_provenance'
down_revision = '0003_processing_steps'
branch_labels = None
depends_on = None


def upgrade():
    additions = {
        'videos': [sa.Column('analysis_metadata', sa.JSON(), nullable=True)],
        'resources': [
            sa.Column('timestamp_seconds', sa.Float(), nullable=True),
            sa.Column('extraction_source', sa.String(30), nullable=True),
            sa.Column('extraction_confidence', sa.Float(), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        ],
        'video_jobs': [
            sa.Column('analyze_visuals', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('language', sa.String(10), nullable=False, server_default='en'),
        ],
    }
    for table, columns in additions.items():
        existing = {c['name'] for c in sa.inspect(op.get_bind()).get_columns(table)}
        for column in columns:
            if column.name not in existing:
                op.add_column(table, column)
    op.execute('UPDATE resources SET updated_at = created_at WHERE updated_at IS NULL')


def downgrade():
    raise NotImplementedError('Preserve provenance fields when rolling back.')
