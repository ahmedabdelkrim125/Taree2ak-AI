from typing import List, Optional

from pydantic import BaseModel, Field

from app.core.constants import HazardCategory, ReportStatus


class CoordinateInput(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    address: Optional[str] = Field(default=None, max_length=300)


class LocationValidateOut(BaseModel):
    valid: bool
    latitude: float
    longitude: float
    address: Optional[str] = None
    detected_area: str
    inside_egypt_bounds: bool


class NearbyReportItem(BaseModel):
    id: str
    hazard_type: HazardCategory
    status: ReportStatus
    area: str
    distance_meters: float


class DuplicateCheckRequest(BaseModel):
    description: str = Field(..., min_length=3, max_length=2000)
    hazard_type: Optional[HazardCategory] = None
    location: CoordinateInput
    radius_meters: int = Field(default=300, ge=10, le=10000)


class DuplicateCandidate(BaseModel):
    report_id: str
    hazard_type: HazardCategory
    status: ReportStatus
    distance_meters: float
    similarity_score: float
    combined_score: float
    reason: str


class DuplicateCheckOut(BaseModel):
    candidates: List[DuplicateCandidate]
    auto_merged: bool = False
    note: str = "Candidates require human review; reports are never automatically merged."


class MapReportItem(BaseModel):
    id: str
    hazard_type: HazardCategory
    status: ReportStatus
    severity: str
    area: str
    approximate_location: CoordinateInput
