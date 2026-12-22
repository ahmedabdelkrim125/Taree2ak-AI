from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import HazardCategory, ReportSeverity, ReportStatus
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    public_reference: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    assignee_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    hazard_type: Mapped[str] = mapped_column(String(64), default=HazardCategory.OTHER.value, index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default=ReportSeverity.UNASSESSED.value, index=True, nullable=False)
    suggested_severity: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default=ReportStatus.PENDING_REVIEW.value, index=True, nullable=False)
    area: Mapped[str] = mapped_column(String(120), default="Greater Cairo", index=True, nullable=False)
    embedding_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    owner = relationship("User", foreign_keys=[user_id], back_populates="reports")
    assignee = relationship("User", foreign_keys=[assignee_id])
    location = relationship("Location", back_populates="report", uselist=False, cascade="all, delete-orphan")
    events = relationship("ReportEvent", back_populates="report", cascade="all, delete-orphan", order_by="ReportEvent.created_at")
    comments = relationship("ReportComment", back_populates="report", cascade="all, delete-orphan", order_by="ReportComment.created_at")
    media_links = relationship("ReportMedia", back_populates="report", cascade="all, delete-orphan")
    ai_analyses = relationship("AIAnalysis", back_populates="report")


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    report_id: Mapped[str] = mapped_column(String(36), ForeignKey("reports.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    area: Mapped[str] = mapped_column(String(120), default="Greater Cairo", nullable=False)

    report = relationship("Report", back_populates="location")


class ReportMedia(Base):
    __tablename__ = "report_media"
    __table_args__ = (UniqueConstraint("report_id", "media_id", name="uq_report_media"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[str] = mapped_column(String(36), ForeignKey("reports.id", ondelete="CASCADE"), index=True, nullable=False)
    media_id: Mapped[str] = mapped_column(String(36), ForeignKey("media.id", ondelete="CASCADE"), index=True, nullable=False)
    attached_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    report = relationship("Report", back_populates="media_links")
    media = relationship("Media", back_populates="report_links")


class ReportEvent(Base):
    __tablename__ = "report_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: f"evt_{uuid4().hex[:12]}")
    report_id: Mapped[str] = mapped_column(String(36), ForeignKey("reports.id", ondelete="CASCADE"), index=True, nullable=False)
    old_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_by: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    report = relationship("Report", back_populates="events")


class ReportComment(Base):
    __tablename__ = "report_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: f"com_{uuid4().hex[:12]}")
    report_id: Mapped[str] = mapped_column(String(36), ForeignKey("reports.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    report = relationship("Report", back_populates="comments")


class ReportDuplicate(Base):
    __tablename__ = "report_duplicates"
    __table_args__ = (UniqueConstraint("report_id", "candidate_report_id", name="uq_report_dup"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[str] = mapped_column(String(36), ForeignKey("reports.id", ondelete="CASCADE"), index=True, nullable=False)
    candidate_report_id: Mapped[str] = mapped_column(String(36), ForeignKey("reports.id", ondelete="CASCADE"), index=True, nullable=False)
    distance_meters: Mapped[float] = mapped_column(Float, nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
