from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


resource_tags = Table(
    "resource_tags",
    Base.metadata,
    Column("resource_id", ForeignKey("resources.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)

collection_resources = Table(
    "collection_resources",
    Base.metadata,
    Column("collection_id", ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True),
    Column("resource_id", ForeignKey("resources.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(320), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                      nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Video(Base):
    __tablename__ = "videos"
    __table_args__ = (
        UniqueConstraint("user_id", "platform", "youtube_video_id",
                         name="uq_video_owner_platform_id"),
    )
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=True, index=True)
    youtube_video_id = Column(String(100), nullable=False, index=True)
    url = Column(String, nullable=False)
    platform = Column(String(30), default="youtube", nullable=False)
    file_sha256 = Column(String(64), index=True)
    language = Column(String(10), default="en")
    title = Column(String(500), default="")
    summary = Column(Text, default="")
    transcript = Column(Text, default="")
    caption_match = Column(Boolean)
    caption_similarity = Column(Float)
    processing_steps = Column(JSON)
    analysis_metadata = Column(JSON)
    warnings = Column(JSON, default=list)
    thumbnail_path = Column(String)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    resources = relationship("Resource", back_populates="video", cascade="all, delete-orphan")
    jobs = relationship("VideoJob", back_populates="video")


class Resource(Base):
    __tablename__ = "resources"
    id = Column(Integer, primary_key=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_type = Column(String(30), default="other", index=True)
    name = Column(String, nullable=False)
    url = Column(String)
    description = Column(Text, default="")
    claim = Column(Text)
    claim_type = Column(String(20))
    timestamp_seconds = Column(Float)
    extraction_source = Column(String(30))
    extraction_confidence = Column(Float)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    url_source = Column(String(20))
    verification_status = Column(String(30), default="unverified", index=True)
    verification_notes = Column(Text)
    verified_url = Column(String)
    confidence_score = Column(Float)
    claim_verdict = Column(String(20))
    claim_explanation = Column(Text)
    claim_quote = Column(Text)
    category = Column(String(30), default="other", index=True)
    notes = Column(Text, default="")
    is_favorite = Column(Boolean, default=False, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    last_checked_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=utcnow)

    video = relationship("Video", back_populates="resources")
    tags = relationship("Tag", secondary=resource_tags, back_populates="resources")
    evidence = relationship("VerificationEvidence", back_populates="resource", cascade="all, delete-orphan")
    verification_runs = relationship(
        "VerificationRun", back_populates="resource", cascade="all, delete-orphan"
    )


class Tag(Base):
    __tablename__ = "tags"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    resources = relationship("Resource", secondary=resource_tags, back_populates="tags")


class VerificationEvidence(Base):
    __tablename__ = "verification_evidence"
    id = Column(Integer, primary_key=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False, index=True)
    source_url = Column(String)
    evidence_type = Column(String(30))
    evidence_text = Column(Text)
    collected_at = Column(DateTime(timezone=True), default=utcnow)
    resource = relationship("Resource", back_populates="evidence")


class VerificationRun(Base):
    __tablename__ = "verification_runs"
    id = Column(Integer, primary_key=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"),
                          nullable=False, index=True)
    label = Column(String(30), nullable=False)
    confidence = Column(Float, nullable=False)
    explanation = Column(Text, nullable=False)
    evidence_snapshot = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    resource = relationship("Resource", back_populates="verification_runs")


class Collection(Base):
    __tablename__ = "collections"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)
    name = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    resources = relationship("Resource", secondary=collection_resources)


class VideoJob(Base):
    __tablename__ = "video_jobs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)
    collection_id = Column(Integer, ForeignKey("collections.id", ondelete="SET NULL"))
    custom_name = Column(String(200))
    analyze_visuals = Column(Boolean, nullable=False, default=False, server_default='false')
    language = Column(String(10), nullable=False, default='en', server_default='en')
    status = Column(String(20), nullable=False, default="queued", index=True)
    current_step = Column(String(100), nullable=False, default="queued")
    progress = Column(Integer, nullable=False, default=0)
    input_url = Column(String)
    file_path = Column(String)
    file_sha256 = Column(String(64), index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="SET NULL"))
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow,
                         nullable=False)
    video = relationship("Video", back_populates="jobs")


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("source_type", "source_id", "chunk_index",
                         name="uq_knowledge_chunk_source"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)
    source_type = Column(String(20), nullable=False, index=True)
    source_id = Column(Integer, nullable=False)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"),
                      nullable=False, index=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"),
                         nullable=True, index=True)
    chunk_index = Column(Integer, nullable=False)
    source_hash = Column(String(64), nullable=False)
    label = Column(String, nullable=False)
    source_url = Column(String)
    content = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=False)
