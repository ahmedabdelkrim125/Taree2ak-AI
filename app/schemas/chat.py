from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.core.constants import HazardCategory, ReportSeverity


class LocationPin(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    address: Optional[str] = Field(default=None, max_length=300)


class ChatSessionCreate(BaseModel):
    title: str = Field(default="Road hazard report", min_length=1, max_length=200)


class ChatSessionOut(BaseModel):
    session_id: str
    title: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_archived: bool = False


class ChatMessageIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    attachment_ids: List[str] = Field(default_factory=list, max_length=5)
    location: Optional[LocationPin] = None


class AIExtractionResult(BaseModel):
    """Strict Pydantic contract for validating LLM/AI structured extraction outputs."""
    intent: str = Field(..., pattern="^(report_hazard|ask_safety|ask_status|greeting|general_question|confirm_report|unknown)$")
    hazard_type: Optional[HazardCategory] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    location_text: Optional[str] = Field(default=None, max_length=300)
    missing_fields: List[str] = Field(default_factory=list)
    suggested_severity: ReportSeverity = ReportSeverity.UNASSESSED
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    immediate_danger: bool = False
    requires_human_review: bool = True


class ChatMessageReply(BaseModel):
    message_id: str
    reply: str
    intent: str
    missing_fields: List[str] = Field(default_factory=list)
    next_action: str
    draft_report_id: Optional[str] = None
    extracted: Optional[AIExtractionResult] = None
    draft_summary: Optional[Dict[str, Any]] = None
    possible_duplicates: List[Dict[str, Any]] = Field(default_factory=list)
    safety_notice: Optional[str] = None
    sources: List[Dict[str, str]] = Field(default_factory=list)
    ai_mode: str = "local_arabic_en_adapter"


class ChatMessageOut(BaseModel):
    message_id: str
    sender: str
    content: str
    created_at: datetime
    metadata: Optional[Dict[str, Any]] = None
