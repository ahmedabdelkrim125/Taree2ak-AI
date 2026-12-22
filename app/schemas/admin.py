from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.core.constants import ReportSeverity, ReportStatus


class AdminStatusUpdateRequest(BaseModel):
    status: ReportStatus
    note: Optional[str] = Field(default=None, max_length=1000)


class AdminSeverityUpdateRequest(BaseModel):
    severity: ReportSeverity
    note: Optional[str] = Field(default=None, max_length=1000)


class AdminAssignRequest(BaseModel):
    assignee_id: str = Field(..., min_length=3, max_length=64)
    note: Optional[str] = Field(default=None, max_length=1000)


class DashboardSummaryOut(BaseModel):
    total_reports: int
    pending_review: int
    verified: int
    assigned: int
    in_progress: int
    resolved: int
    rejected: int
    duplicate: int
    cancelled: int
    by_severity: Dict[str, int]


class HazardAnalyticsItem(BaseModel):
    hazard_type: str
    label_ar: str
    count: int


class AreaAnalyticsItem(BaseModel):
    area: str
    count: int
