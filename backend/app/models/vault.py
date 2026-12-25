from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, Table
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


class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True)
    youtube_video_id = Column(String(20), unique=True, nullable=False, index=True)
    url = Column(String, nullable=False)
    language = Column(String(10), default="en")
    summary = Column(Text, default="")
    transcript = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    resources = relationship("Resource", back_populates="video", cascade="all, delete-orphan")


class Resource(Base):
    __tablename__ = "resources"
    id = Column(Integer, primary_key=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_type = Column(String(30), default="other", index=True)
    name = Column(String, nullable=False)
    url = Column(String)
    description = Column(Text, default="")
    claim = Column(Text)
    verification_status = Column(String(30), default="unverified", index=True)
    verification_notes = Column(Text)
    verified_url = Column(String)
    confidence_score = Column(Float)
    claim_verdict = Column(String(20))
    claim_explanation = Column(Text)
    claim_quote = Column(Text)
    last_checked_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=utcnow)

    video = relationship("Video", back_populates="resources")
    tags = relationship("Tag", secondary=resource_tags, back_populates="resources")
    evidence = relationship("VerificationEvidence", back_populates="resource", cascade="all, delete-orphan")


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