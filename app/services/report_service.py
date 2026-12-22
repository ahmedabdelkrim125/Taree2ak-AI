import json
from typing import List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.constants import (
    CITIZEN_CANCELLABLE_STATUSES,
    CITIZEN_EDITABLE_STATUSES,
    HazardCategory,
    ReportSeverity,
    ReportStatus,
    UserRole,
)
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.media import Media
from app.models.report import (
    Location,
    Report,
    ReportComment,
    ReportDuplicate,
    ReportEvent,
    ReportMedia,
)
from app.models.user import User
from app.schemas.report import ReportCreateRequest, ReportUpdateRequest
from app.services.ai.embeddings import compute_embedding
from app.services.ai.safety import apply_severity_rules
from app.services.duplicate_service import find_duplicate_candidates
from app.services.location_service import detect_area

PRIVILEGED_ROLES = {UserRole.REVIEWER.value, UserRole.ADMIN.value, UserRole.SYSTEM_ADMIN.value}


def _next_public_reference(db: Session) -> str:
    count = db.query(func.count(Report.id)).scalar() or 0
    candidate_num = 101 + count
    while db.query(Report.id).filter(Report.public_reference == f"TR-{candidate_num:06d}").first():
        candidate_num += 1
    return f"TR-{candidate_num:06d}"


def get_report_by_identifier(db: Session, identifier: str) -> Report:
    report = (
        db.query(Report)
        .options(
            joinedload(Report.location),
            joinedload(Report.media_links),
            joinedload(Report.events),
            joinedload(Report.comments),
        )
        .filter((Report.public_reference == identifier) | (Report.id == identifier))
        .first()
    )
    if not report:
        raise NotFoundError("Report not found", code="REPORT_NOT_FOUND")
    return report


def ensure_report_read_access(report: Report, user: User) -> None:
    if user.role in PRIVILEGED_ROLES:
        return
    if report.user_id != user.id:
        raise ForbiddenError("You do not have permission to access this report")


def create_report(db: Session, user: User, payload: ReportCreateRequest) -> Report:
    # Verify all attached media belong to this user
    attached_media: List[Media] = []
    for media_id in dict.fromkeys(payload.attachment_ids):
        media = db.query(Media).filter(Media.id == media_id).first()
        if not media:
            raise NotFoundError(f"Attachment '{media_id}' not found", code="ATTACHMENT_NOT_FOUND")
        if media.user_id != user.id and user.role not in PRIVILEGED_ROLES:
            raise ForbiddenError("You cannot attach media uploaded by another user")
        attached_media.append(media)

    area = payload.location.area or detect_area(
        payload.location.latitude,
        payload.location.longitude,
        payload.location.address,
    )
    pub_ref = _next_public_reference(db)
    suggested_sev = apply_severity_rules(
        payload.hazard_type,
        ReportSeverity.MEDIUM,
        f"{payload.title} {payload.description}",
    )
    embedding = compute_embedding(f"{payload.title} {payload.description} {payload.location.address or ''}")

    report = Report(
        public_reference=pub_ref,
        user_id=user.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        hazard_type=payload.hazard_type.value,
        # Authoritative severity stays unassessed until human review (RFC 7.3)
        severity=ReportSeverity.UNASSESSED.value,
        suggested_severity=suggested_sev.value,
        status=ReportStatus.PENDING_REVIEW.value,
        area=area,
        embedding_json=json.dumps(embedding),
    )
    db.add(report)
    db.flush()

    db.add(
        Location(
            report_id=report.id,
            latitude=payload.location.latitude,
            longitude=payload.location.longitude,
            address=payload.location.address,
            area=area,
        )
    )

    for m in attached_media:
        db.add(ReportMedia(report_id=report.id, media_id=m.id))

    # Write immutable lifecycle audit events
    db.add(
        ReportEvent(
            report_id=report.id,
            old_status=None,
            new_status=ReportStatus.SUBMITTED.value,
            changed_by=user.id,
            note="Report submitted by citizen",
        )
    )
    db.add(
        ReportEvent(
            report_id=report.id,
            old_status=ReportStatus.SUBMITTED.value,
            new_status=ReportStatus.PENDING_REVIEW.value,
            changed_by=user.id,
            note=f"Queued for human review (AI suggested severity: {suggested_sev.value})",
        )
    )

    # Record candidate duplicates without auto-merging
    dups = find_duplicate_candidates(
        db=db,
        description=f"{payload.title} {payload.description}",
        latitude=payload.location.latitude,
        longitude=payload.location.longitude,
        hazard_type=payload.hazard_type.value,
        radius_meters=300,
        exclude_report_id=report.id,
    )
    for dup in dups:
        cand = db.query(Report).filter(Report.public_reference == dup["report_id"]).first()
        if cand:
            db.add(
                ReportDuplicate(
                    report_id=report.id,
                    candidate_report_id=cand.id,
                    distance_meters=dup["distance_meters"],
                    similarity_score=dup["similarity_score"],
                    reason=dup["reason"],
                )
            )

    db.commit()
    db.refresh(report)
    return get_report_by_identifier(db, report.id)


def list_user_reports(
    db: Session,
    user: User,
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    hazard_type: Optional[str] = None,
) -> Tuple[List[Report], int]:
    q = db.query(Report).filter(Report.user_id == user.id)
    if status:
        q = q.filter(Report.status == status)
    if hazard_type:
        q = q.filter(Report.hazard_type == hazard_type)
    total = q.count()
    items = (
        q.order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def update_report(db: Session, report: Report, user: User, payload: ReportUpdateRequest) -> Report:
    if report.user_id != user.id:
        raise ForbiddenError("Only the report owner can edit this report")
    if ReportStatus(report.status) not in CITIZEN_EDITABLE_STATUSES:
        raise ConflictError(
            f"Report in status '{report.status}' can no longer be edited by the owner",
            code="REPORT_LOCKED",
        )

    if payload.title is not None:
        report.title = payload.title.strip()
    if payload.description is not None:
        report.description = payload.description.strip()
    if payload.hazard_type is not None:
        report.hazard_type = payload.hazard_type.value
    if payload.address is not None and report.location:
        report.location.address = payload.address.strip()
        report.area = detect_area(report.location.latitude, report.location.longitude, report.location.address)
        report.location.area = report.area

    report.embedding_json = json.dumps(
        compute_embedding(f"{report.title} {report.description} {report.location.address if report.location else ''}")
    )
    db.add(report)
    db.commit()
    return get_report_by_identifier(db, report.id)


def attach_media(db: Session, report: Report, user: User, media_id: str) -> ReportMedia:
    if report.user_id != user.id:
        raise ForbiddenError("Only the report owner can attach media")
    media = db.query(Media).filter(Media.id == media_id).first()
    if not media:
        raise NotFoundError("Media not found", code="MEDIA_NOT_FOUND")
    if media.user_id != user.id and user.role not in PRIVILEGED_ROLES:
        raise ForbiddenError("You do not own this media item")
    exists = (
        db.query(ReportMedia)
        .filter(ReportMedia.report_id == report.id, ReportMedia.media_id == media_id)
        .first()
    )
    if exists:
        raise ConflictError("Media is already attached to this report", code="ALREADY_ATTACHED")
    link = ReportMedia(report_id=report.id, media_id=media_id)
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def add_comment(db: Session, report: Report, user: User, comment_text: str) -> ReportComment:
    ensure_report_read_access(report, user)
    comment = ReportComment(report_id=report.id, user_id=user.id, comment=comment_text.strip())
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


def cancel_report(db: Session, report: Report, user: User, reason: str) -> Report:
    if report.user_id != user.id:
        raise ForbiddenError("Only the report owner can cancel this report")
    if ReportStatus(report.status) not in CITIZEN_CANCELLABLE_STATUSES:
        raise ConflictError(
            f"Report in status '{report.status}' cannot be cancelled under policy",
            code="CANCELLATION_NOT_ALLOWED",
        )
    old_status = report.status
    report.status = ReportStatus.CANCELLED.value
    db.add(
        ReportEvent(
            report_id=report.id,
            old_status=old_status,
            new_status=ReportStatus.CANCELLED.value,
            changed_by=user.id,
            note=f"Cancelled by owner: {reason.strip()}",
        )
    )
    db.commit()
    db.refresh(report)
    return report
