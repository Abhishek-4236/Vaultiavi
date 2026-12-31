"""Create VaultAvi's authenticated schema and extend Phase 1 tables."""

from alembic import op
import sqlalchemy as sa

from app.database import Base
from app.models import vault  # noqa: F401

revision = "0001_secure_vault"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if bind.dialect.name == "postgresql" and bind.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM pg_available_extensions "
            "WHERE name = 'vector')"
        )
    ).scalar():
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            table.create(bind=bind, checkfirst=True)
            existing_tables.add(table.name)

    additions = {
        "videos": [
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("platform", sa.String(length=30), nullable=False, server_default="youtube"),
            sa.Column("file_sha256", sa.String(length=64), nullable=True),
            sa.Column("title", sa.String(length=500), nullable=True, server_default=""),
            sa.Column("caption_match", sa.Boolean(), nullable=True),
            sa.Column("caption_similarity", sa.Float(), nullable=True),
            sa.Column("warnings", sa.JSON(), nullable=True),
            sa.Column("thumbnail_path", sa.String(), nullable=True),
        ],
        "resources": [
            sa.Column("category", sa.String(length=30), nullable=True, server_default="other"),
            sa.Column("notes", sa.Text(), nullable=True, server_default=""),
            sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("claim_type", sa.String(length=20), nullable=True),
            sa.Column("url_source", sa.String(length=20), nullable=True),
        ],
    }

    inspector = sa.inspect(bind)
    for table_name, columns in additions.items():
        if table_name not in existing_tables:
            continue
        present = {column["name"] for column in inspector.get_columns(table_name)}
        for column in columns:
            if column.name not in present:
                op.add_column(table_name, column)

    video_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("videos")
    }
    if "user_id" in video_columns:
        indexes = {
            index["name"] for index in sa.inspect(bind).get_indexes("videos")
        }
        if "ix_videos_user_id" not in indexes:
            op.create_index("ix_videos_user_id", "videos", ["user_id"])
        owner_fk_exists = any(
            foreign_key.get("constrained_columns") == ["user_id"]
            for foreign_key in sa.inspect(bind).get_foreign_keys("videos")
        )
        if bind.dialect.name == "postgresql" and not owner_fk_exists:
            op.create_foreign_key(
                "fk_videos_user_id_users",
                "videos",
                "users",
                ["user_id"],
                ["id"],
                ondelete="CASCADE",
            )
        unique_exists = any(
            constraint.get("column_names") == [
                "user_id", "platform", "youtube_video_id"
            ]
            for constraint in sa.inspect(bind).get_unique_constraints("videos")
        )
        if bind.dialect.name == "postgresql" and not unique_exists:
            op.create_unique_constraint(
                "uq_video_owner_platform_id",
                "videos",
                ["user_id", "platform", "youtube_video_id"],
            )
    resource_columns = {
        column["name"] for column in sa.inspect(bind).get_columns("resources")
    }
    if "category" in resource_columns:
        indexes = {
            index["name"] for index in sa.inspect(bind).get_indexes("resources")
        }
        if "ix_resources_category" not in indexes:
            op.create_index("ix_resources_category", "resources", ["category"])


def downgrade():
    raise NotImplementedError(
        "The initial vault migration is intentionally irreversible to protect "
        "existing Phase 1 data."
    )
