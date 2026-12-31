"""Replace the legacy global video index with a nonunique lookup index."""
from alembic import op
import sqlalchemy as sa

revision = '0005_owner_video_index'
down_revision = '0004_provenance'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return
    inspector = sa.inspect(bind)
    constraints = inspector.get_unique_constraints('videos')
    if not any(c['column_names'] == ['user_id', 'platform', 'youtube_video_id']
               for c in constraints):
        raise RuntimeError('Owner-scoped video uniqueness must exist before migration.')
    for index in inspector.get_indexes('videos'):
        if (index['name'] == 'ix_videos_youtube_video_id' and index['unique']
                and index['column_names'] == ['youtube_video_id']
                and not index.get('duplicates_constraint')):
            op.drop_index(index['name'], table_name='videos')
            op.create_index(index['name'], 'videos', ['youtube_video_id'], unique=False)


def downgrade():
    raise RuntimeError('Global video uniqueness cannot safely be restored after multiple owners use a video.')
