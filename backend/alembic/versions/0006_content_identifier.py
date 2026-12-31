"""Allow identifiers for websites and other non-video content."""
from alembic import op
import sqlalchemy as sa

revision = '0006_content_identifier'
down_revision = '0005_owner_video_index'
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name == 'postgresql':
        op.alter_column('videos', 'youtube_video_id', existing_type=sa.String(20),
                        type_=sa.String(100), existing_nullable=False)


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        if bind.execute(sa.text('SELECT 1 FROM videos WHERE length(youtube_video_id) > 20 LIMIT 1')).first():
            raise RuntimeError('Content identifiers exceed the old column size.')
        op.alter_column('videos', 'youtube_video_id', existing_type=sa.String(100),
                        type_=sa.String(20), existing_nullable=False)
