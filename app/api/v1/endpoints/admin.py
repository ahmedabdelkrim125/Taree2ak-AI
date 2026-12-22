from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.constants import HazardCategory, ReportSeverity, ReportStatus, UserRole
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminAssignRequest,
    AdminSeverityUpdateRequest,
    AdminStatusUpdateRequest,
    AreaAnalyticsItem,
    DashboardSummaryOut,
    HazardAnalyticsItem,
)
from app.schemas.common import APIResponse, PaginatedData
from app.schemas.report import ReportSummaryOut
from app.services import admin_service, report_service

router = APIRouter(prefix="/admin", tags=["Admin"])

REVIEWER_OR_ADMIN = require_roles([UserRole.REVIEWER, UserRole.ADMIN, UserRole.SYSTEM_ADMIN])
ADMIN_ONLY = require_roles([UserRole.ADMIN, UserRole.SYSTEM_ADMIN])


@router.get("/dashboard/summary", response_model=APIResponse[DashboardSummaryOut])
def dashboard_summary(
    _admin: User = Depends(ADMIN_ONLY),
    db: Session = Depends(get_db),
):
    summary = admin_service.get_dashboard_summary(db)
    return APIResponse(data=DashboardSummaryOut(**summary))


@router.get("/reports", response_model=APIResponse[PaginatedData[ReportSummaryOut]])
def search_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[ReportStatus] = Query(None, alias="status"),
    hazard_type: Optional[HazardCategory] = Query(None),
    severity: Optional[ReportSeverity] = Query(None),
    area: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    _staff: User = Depends(REVIEWER_OR_ADMIN),
    db: Session = Depends(get_db),
):
    items, total = admin_service.search_all_reports(
        db,
        page=page,
        page_size=page_size,
        status=status_filter.value if status_filter else None,
        hazard_type=hazard_type.value if hazard_type else None,
        severity=severity.value if severity else None,
        area=area,
        q=q,
    )
    return APIResponse(
        data=PaginatedData(
            items=[
                ReportSummaryOut(
                    id=r.public_reference,
                    title=r.title,
                    hazard_type=HazardCategory(r.hazard_type),
                    status=ReportStatus(r.status),
                    severity=ReportSeverity(r.severity),
                    area=r.area,
                    created_at=r.created_at,
                )
                for r in items
            ],
            page=page,
            page_size=page_size,
            total=total,
        )
    )


@router.patch("/reports/{report_id}/status", response_model=APIResponse[dict])
def change_report_status(
    report_id: str,
    payload: AdminStatusUpdateRequest,
    staff: User = Depends(REVIEWER_OR_ADMIN),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    updated = admin_service.update_report_status(db, report, staff, payload.status, payload.note)
    return APIResponse(
        data={"id": updated.public_reference, "status": updated.status},
        message="Report status updated and logged",
    )


@router.patch("/reports/{report_id}/severity", response_model=APIResponse[dict])
def change_report_severity(
    report_id: str,
    payload: AdminSeverityUpdateRequest,
    staff: User = Depends(REVIEWER_OR_ADMIN),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    updated = admin_service.update_report_severity(db, report, staff, payload.severity, payload.note)
    return APIResponse(
        data={"id": updated.public_reference, "severity": updated.severity},
        message="Report severity updated and logged",
    )


@router.post("/reports/{report_id}/assign", response_model=APIResponse[dict])
def assign_report(
    report_id: str,
    payload: AdminAssignRequest,
    admin: User = Depends(ADMIN_ONLY),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    updated = admin_service.assign_report(db, report, admin, payload.assignee_id, payload.note)
    return APIResponse(
        data={
            "id": updated.public_reference,
            "assignee_id": updated.assignee_id,
            "status": updated.status,
        },
        message="Report assigned",
    )


@router.get("/analytics/hazards", response_model=APIResponse[dict])
def hazard_analytics(
    _admin: User = Depends(ADMIN_ONLY),
    db: Session = Depends(get_db),
):
    items: List[dict] = admin_service.get_hazard_analytics(db)
    return APIResponse(data={"items": [HazardAnalyticsItem(**i).model_dump() for i in items]})


@router.get("/analytics/areas", response_model=APIResponse[dict])
def area_analytics(
    _admin: User = Depends(ADMIN_ONLY),
    db: Session = Depends(get_db),
):
    items: List[dict] = admin_service.get_area_analytics(db)
    return APIResponse(data={"items": [AreaAnalyticsItem(**i).model_dump() for i in items]})
