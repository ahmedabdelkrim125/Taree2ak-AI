from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AIAnalysis(Base):
    __tablename__ = "ai_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: f"ana_{uuid4().hex[:12]}")
    report_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("reports.id", ondelete="SET NULL"), index=True, nullable=True)
    media_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("media.id", ondelete="SET NULL"), index=True, nullable=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(32), default="vision", nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="1.0.0", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    report = relationship("Report", back_populates="ai_analyses")
