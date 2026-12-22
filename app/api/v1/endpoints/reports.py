from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.constants import (
    PROTOTYPE_DISCLAIMER_EN,
    HazardCategory,
    ReportSeverity,
    ReportStatus,
)
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import APIResponse, PaginatedData
from app.schemas.report import (
    AttachMediaRequest,
    ReportCancelRequest,
    ReportCommentOut,
    ReportCommentRequest,
    ReportCreateOut,
    ReportCreateRequest,
    ReportDetailOut,
    ReportEventOut,
    ReportLocationOut,
    ReportSummaryOut,
    ReportUpdateRequest,
)
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Reports"])


def _to_detail(report) -> ReportDetailOut:
    loc = None
    if report.location:
        loc = ReportLocationOut(
            latitude=report.location.latitude,
            longitude=report.location.longitude,
            address=report.location.address,
            area=report.location.area,
        )
    return ReportDetailOut(
        id=report.public_reference,
        title=report.title,
        description=report.description,
        hazard_type=HazardCategory(report.hazard_type),
        status=ReportStatus(report.status),
        severity=ReportSeverity(report.severity),
        suggested_severity=ReportSeverity(report.suggested_severity) if report.suggested_severity else None,
        area=report.area,
        location=loc,
        attachment_ids=[lnk.media_id for lnk in report.media_links],
        assignee_id=report.assignee_id,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.post("", response_model=APIResponse[ReportCreateOut], status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.create_report(db, current_user, payload)
    return APIResponse(
        data=ReportCreateOut(
            id=report.public_reference,
            status=ReportStatus(report.status),
            severity=ReportSeverity(report.severity),
            suggested_severity=ReportSeverity(report.suggested_severity) if report.suggested_severity else None,
            hazard_type=HazardCategory(report.hazard_type),
            created_at=report.created_at,
            disclaimer=PROTOTYPE_DISCLAIMER_EN,
        ),
        message="Report created and queued for human review",
    )


@router.get("", response_model=APIResponse[PaginatedData[ReportSummaryOut]])
def list_my_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[ReportStatus] = Query(None, alias="status"),
    hazard_type: Optional[HazardCategory] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = report_service.list_user_reports(
        db,
        current_user,
        page=page,
        page_size=page_size,
        status=status_filter.value if status_filter else None,
        hazard_type=hazard_type.value if hazard_type else None,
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


@router.get("/{report_id}", response_model=APIResponse[ReportDetailOut])
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    report_service.ensure_report_read_access(report, current_user)
    return APIResponse(data=_to_detail(report))


@router.patch("/{report_id}", response_model=APIResponse[dict])
def update_report(
    report_id: str,
    payload: ReportUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    updated = report_service.update_report(db, report, current_user, payload)
    return APIResponse(data={"id": updated.public_reference, "updated": True}, message="Report updated")


@router.post("/{report_id}/attachments", response_model=APIResponse[dict])
def attach_media(
    report_id: str,
    payload: AttachMediaRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    link = report_service.attach_media(db, report, current_user, payload.media_id)
    return APIResponse(
        data={"report_id": report.public_reference, "media_id": link.media_id},
        message="Media attached to report",
    )


@router.get("/{report_id}/timeline", response_model=APIResponse[dict])
def get_report_timeline(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    report_service.ensure_report_read_access(report, current_user)
    events = [
        ReportEventOut(
            event_id=e.id,
            old_status=e.old_status,
            new_status=e.new_status,
            changed_by=e.changed_by,
            note=e.note,
            changed_at=e.created_at,
        ).model_dump(mode="json")
        for e in report.events
    ]
    return APIResponse(data={"items": events})


@router.post("/{report_id}/comments", response_model=APIResponse[ReportCommentOut], status_code=status.HTTP_201_CREATED)
def add_report_comment(
    report_id: str,
    payload: ReportCommentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    comment = report_service.add_comment(db, report, current_user, payload.comment)
    return APIResponse(
        data=ReportCommentOut(
            comment_id=comment.id,
            user_id=comment.user_id,
            comment=comment.comment,
            created_at=comment.created_at,
        ),
        message="Comment added",
    )


@router.post("/{report_id}/cancel", response_model=APIResponse[dict])
def cancel_report(
    report_id: str,
    payload: ReportCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = report_service.get_report_by_identifier(db, report_id)
    cancelled = report_service.cancel_report(db, report, current_user, payload.reason)
    return APIResponse(
        data={"id": cancelled.public_reference, "status": cancelled.status},
        message="Report cancelled",
    )
