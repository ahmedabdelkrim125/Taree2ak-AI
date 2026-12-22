from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AnalyzeImageRequest(BaseModel):
    media_id: str = Field(..., min_length=3, max_length=64)
    context: Optional[str] = Field(default=None, max_length=500)
    report_id: Optional[str] = Field(default=None, max_length=64)


class VisualObservation(BaseModel):
    label: str
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    details: Optional[str] = None


class ImageAnalysisOut(BaseModel):
    analysis_id: str
    media_id: Optional[str] = None
    model_name: str
    model_version: str
    status: str
    observations: List[VisualObservation] = Field(default_factory=list)
    summary: str
    requires_human_review: bool = True
    limitations: List[str] = Field(default_factory=list)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
