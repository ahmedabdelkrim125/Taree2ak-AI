from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.api.v1.deps import get_current_user
from app.core.constants import HazardCategory, ReportStatus
from app.core.database import get_db
from app.models.report import Report
from app.models.user import User
from app.schemas.common import APIResponse
from app.schemas.location import (
    CoordinateInput,
    DuplicateCandidate,
    DuplicateCheckOut,
    DuplicateCheckRequest,
    LocationValidateOut,
    MapReportItem,
    NearbyReportItem,
)
from app.services.duplicate_service import find_duplicate_candidates
from app.services.location_service import (
    PUBLIC_MAP_VISIBLE_STATUSES,
    detect_area,
    haversine_meters,
    is_inside_egypt,
    round_approximate_coord,
)

router = APIRouter(tags=["Locations & Duplicates"])


@router.post("/locations/validate", response_model=APIResponse[LocationValidateOut])
def validate_location(
    payload: CoordinateInput,
    _current_user: User = Depends(get_current_user),
):
    return APIResponse(
        data=LocationValidateOut(
            valid=True,
            latitude=payload.latitude,
            longitude=payload.longitude,
            address=payload.address,
            detected_area=detect_area(payload.latitude, payload.longitude, payload.address),
            inside_egypt_bounds=is_inside_egypt(payload.latitude, payload.longitude),
        )
    )


@router.get("/locations/nearby-reports", response_model=APIResponse[dict])
def nearby_reports(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    radius_meters: int = Query(1000, ge=50, le=50000),
    hazard_type: Optional[HazardCategory] = Query(None),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Report).options(joinedload(Report.location)).filter(
        Report.status.in_(PUBLIC_MAP_VISIBLE_STATUSES)
    )
    if hazard_type:
        q = q.filter(Report.hazard_type == hazard_type.value)

    items = []
    for rep in q.all():
        if not rep.location:
            continue
        dist = haversine_meters(latitude, longitude, rep.location.latitude, rep.location.longitude)
        if dist <= radius_meters:
            items.append(
                NearbyReportItem(
                    id=rep.public_reference,
                    hazard_type=HazardCategory(rep.hazard_type),
                    status=ReportStatus(rep.status),
                    area=rep.area,
                    distance_meters=round(dist, 1),
                )
            )
    items.sort(key=lambda i: i.distance_meters)
    return APIResponse(data={"items": [i.model_dump(mode="json") for i in items]})


@router.post("/reports/check-duplicates", response_model=APIResponse[DuplicateCheckOut])
def check_duplicates(
    payload: DuplicateCheckRequest,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw_candidates = find_duplicate_candidates(
        db=db,
        description=payload.description,
        latitude=payload.location.latitude,
        longitude=payload.location.longitude,
        hazard_type=payload.hazard_type.value if payload.hazard_type else None,
        radius_meters=payload.radius_meters,
    )
    candidates = [
        DuplicateCandidate(
            report_id=c["report_id"],
            hazard_type=HazardCategory(c["hazard_type"]),
            status=ReportStatus(c["status"]),
            distance_meters=c["distance_meters"],
            similarity_score=c["similarity_score"],
            combined_score=c["combined_score"],
            reason=c["reason"],
        )
        for c in raw_candidates
    ]
    return APIResponse(data=DuplicateCheckOut(candidates=candidates, auto_merged=False))


@router.get("/reports/map", response_model=APIResponse[dict])
def get_map_reports(
    hazard_type: Optional[HazardCategory] = Query(None),
    status_filter: Optional[ReportStatus] = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    """Privacy-safe approximate map summaries (no reporter identities or exact pins exposed)."""
    q = db.query(Report).options(joinedload(Report.location)).filter(
        Report.status.in_(PUBLIC_MAP_VISIBLE_STATUSES)
    )
    if hazard_type:
        q = q.filter(Report.hazard_type == hazard_type.value)
    if status_filter:
        q = q.filter(Report.status == status_filter.value)

    items = []
    for rep in q.all():
        if not rep.location:
            continue
        items.append(
            MapReportItem(
                id=rep.public_reference,
                hazard_type=HazardCategory(rep.hazard_type),
                status=ReportStatus(rep.status),
                severity=rep.severity,
                area=rep.area,
                approximate_location=CoordinateInput(
                    latitude=round_approximate_coord(rep.location.latitude),
                    longitude=round_approximate_coord(rep.location.longitude),
                ),
            ).model_dump(mode="json")
        )
    return APIResponse(data={"items": items})
