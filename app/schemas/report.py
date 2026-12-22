from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.core.constants import HazardCategory, ReportSeverity, ReportStatus


class ReportLocationIn(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    address: Optional[str] = Field(default=None, max_length=300)
    area: Optional[str] = Field(default=None, max_length=120)


class ReportLocationOut(BaseModel):
    latitude: float
    longitude: float
    address: Optional[str] = None
    area: str


class ReportCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=2000)
    hazard_type: HazardCategory
    location: ReportLocationIn
    attachment_ids: List[str] = Field(default_factory=list, max_length=10)


class ReportUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    hazard_type: Optional[HazardCategory] = None
    address: Optional[str] = Field(default=None, max_length=300)


class AttachMediaRequest(BaseModel):
    media_id: str = Field(..., min_length=3, max_length=64)


class ReportCommentRequest(BaseModel):
    comment: str = Field(..., min_length=2, max_length=1500)


class ReportCancelRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)


class ReportCreateOut(BaseModel):
    id: str
    status: ReportStatus
    severity: ReportSeverity
    suggested_severity: Optional[ReportSeverity] = None
    hazard_type: HazardCategory
    created_at: datetime
    disclaimer: str


class ReportSummaryOut(BaseModel):
    id: str
    title: str
    hazard_type: HazardCategory
    status: ReportStatus
    severity: ReportSeverity
    area: str
    created_at: datetime


class ReportDetailOut(BaseModel):
    id: str
    title: str
    description: str
    hazard_type: HazardCategory
    status: ReportStatus
    severity: ReportSeverity
    suggested_severity: Optional[ReportSeverity] = None
    area: str
    location: Optional[ReportLocationOut] = None
    attachment_ids: List[str] = Field(default_factory=list)
    assignee_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ReportEventOut(BaseModel):
    event_id: str
    old_status: Optional[str] = None
    new_status: str
    changed_by: Optional[str] = None
    note: Optional[str] = None
    changed_at: datetime


class ReportCommentOut(BaseModel):
    comment_id: str
    user_id: Optional[str] = None
    comment: str
    created_at: datetime
