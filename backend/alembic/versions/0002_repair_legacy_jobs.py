"""Complete ownership and intake fields for legacy installations."""
from alembic import op
import sqlalchemy as sa

revision = "0002_repair_legacy_jobs"
down_revision = "0001_secure_vault"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    jobs = {column['name'] for column in inspector.get_columns('video_jobs')}
    if 'collection_id' not in jobs:
        op.add_column('video_jobs', sa.Column('collection_id', sa.Integer(), nullable=True))
    if 'custom_name' not in jobs:
        op.add_column('video_jobs', sa.Column('custom_name', sa.String(200), nullable=True))
    chunks = {column['name'] for column in sa.inspect(bind).get_columns('knowledge_chunks')}
    if 'user_id' not in chunks:
        op.add_column('knowledge_chunks', sa.Column('user_id', sa.Integer(), nullable=True))
    # Only inherit ownership from the associated video. Unowned legacy records stay private.
    op.execute(sa.text(
        'UPDATE knowledge_chunks SET user_id = '
        '(SELECT videos.user_id FROM videos WHERE videos.id = knowledge_chunks.video_id) '
        'WHERE user_id IS NULL'
    ))
    if bind.dialect.name == 'postgresql':
        for table, column, target, name, ondelete in [
            ('video_jobs', 'collection_id', 'collections', 'fk_video_jobs_collection', 'SET NULL'),
            ('knowledge_chunks', 'user_id', 'users', 'fk_knowledge_chunks_user', 'CASCADE'),
        ]:
            keys = sa.inspect(bind).get_foreign_keys(table)
            if not any(key['constrained_columns'] == [column] for key in keys):
                op.create_foreign_key(name, table, target, [column], ['id'], ondelete=ondelete)
    indexes = {index['name'] for index in sa.inspect(bind).get_indexes('knowledge_chunks')}
    if 'ix_knowledge_chunks_user_id' not in indexes:
        op.create_index('ix_knowledge_chunks_user_id', 'knowledge_chunks', ['user_id'])


def downgrade():
    raise NotImplementedError('Ownership data must be preserved during rollback.')
