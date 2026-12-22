from typing import Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.constants import (
    ALLOWED_STATUS_TRANSITIONS,
    HAZARD_LABELS_AR,
    HazardCategory,
    ReportSeverity,
    ReportStatus,
    UserRole,
)
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.report import Report, ReportEvent
from app.models.user import User


def get_dashboard_summary(db: Session) -> Dict:
    total = db.query(func.count(Report.id)).scalar() or 0
    status_rows = db.query(Report.status, func.count(Report.id)).group_by(Report.status).all()
    by_status = {row[0]: row[1] for row in status_rows}

    sev_rows = db.query(Report.severity, func.count(Report.id)).group_by(Report.severity).all()
    by_severity = {sev.value: 0 for sev in ReportSeverity}
    for sev, cnt in sev_rows:
        by_severity[sev] = cnt

    return {
        "total_reports": total,
        "pending_review": by_status.get(ReportStatus.PENDING_REVIEW.value, 0),
        "verified": by_status.get(ReportStatus.VERIFIED.value, 0),
        "assigned": by_status.get(ReportStatus.ASSIGNED.value, 0),
        "in_progress": by_status.get(ReportStatus.IN_PROGRESS.value, 0),
        "resolved": by_status.get(ReportStatus.RESOLVED.value, 0),
        "rejected": by_status.get(ReportStatus.REJECTED.value, 0),
        "duplicate": by_status.get(ReportStatus.DUPLICATE.value, 0),
        "cancelled": by_status.get(ReportStatus.CANCELLED.value, 0),
        "by_severity": by_severity,
    }


def search_all_reports(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    hazard_type: Optional[str] = None,
    severity: Optional[str] = None,
    area: Optional[str] = None,
    q: Optional[str] = None,
) -> Tuple[List[Report], int]:
    query = db.query(Report)
    if status:
        query = query.filter(Report.status == status)
    if hazard_type:
        query = query.filter(Report.hazard_type == hazard_type)
    if severity:
        query = query.filter(Report.severity == severity)
    if area:
        query = query.filter(Report.area.ilike(f"%{area}%"))
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            (Report.title.ilike(pattern))
            | (Report.description.ilike(pattern))
            | (Report.public_reference.ilike(pattern))
        )
    total = query.count()
    items = (
        query.order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def update_report_status(
    db: Session,
    report: Report,
    actor: User,
    new_status: ReportStatus,
    note: Optional[str] = None,
) -> Report:
    current = ReportStatus(report.status)
    if current == new_status:
        raise ConflictError(f"Report is already in status '{new_status.value}'", code="INVALID_STATUS_TRANSITION")
    allowed = ALLOWED_STATUS_TRANSITIONS.get(current, set())
    if new_status not in allowed:
        raise ConflictError(
            f"Transition from '{current.value}' to '{new_status.value}' is not allowed. "
            f"Allowed: {[s.value for s in allowed]}",
            code="INVALID_STATUS_TRANSITION",
        )
    old_status = report.status
    report.status = new_status.value
    db.add(report)
    db.add(
        ReportEvent(
            report_id=report.id,
            old_status=old_status,
            new_status=new_status.value,
            changed_by=actor.id,
            note=note or f"Status updated by {actor.role}",
        )
    )
    db.commit()
    db.refresh(report)
    return report


def update_report_severity(
    db: Session,
    report: Report,
    actor: User,
    new_severity: ReportSeverity,
    note: Optional[str] = None,
) -> Report:
    old_sev = report.severity
    report.severity = new_severity.value
    db.add(report)
    db.add(
        ReportEvent(
            report_id=report.id,
            old_status=report.status,
            new_status=report.status,
            changed_by=actor.id,
            note=f"Severity changed: {old_sev} -> {new_severity.value}. {note or ''}".strip(),
        )
    )
    db.commit()
    db.refresh(report)
    return report


def assign_report(
    db: Session,
    report: Report,
    actor: User,
    assignee_id: str,
    note: Optional[str] = None,
) -> Report:
    assignee = db.query(User).filter(User.id == assignee_id).first()
    if not assignee:
        raise NotFoundError("Assignee user not found", code="ASSIGNEE_NOT_FOUND")
    if assignee.role not in {UserRole.REVIEWER.value, UserRole.ADMIN.value, UserRole.SYSTEM_ADMIN.value}:
        raise BadRequestError("Reports can only be assigned to a reviewer or administrator", code="INVALID_ASSIGNEE_ROLE")

    report.assignee_id = assignee.id
    old_status = report.status
    if ReportStatus.ASSIGNED in ALLOWED_STATUS_TRANSITIONS.get(ReportStatus(report.status), set()):
        report.status = ReportStatus.ASSIGNED.value
    db.add(report)
    db.add(
        ReportEvent(
            report_id=report.id,
            old_status=old_status,
            new_status=report.status,
            changed_by=actor.id,
            note=f"Assigned to {assignee.full_name} ({assignee.id}). {note or ''}".strip(),
        )
    )
    db.commit()
    db.refresh(report)
    return report


def get_hazard_analytics(db: Session) -> List[Dict]:
    rows = (
        db.query(Report.hazard_type, func.count(Report.id))
        .group_by(Report.hazard_type)
        .order_by(func.count(Report.id).desc())
        .all()
    )
    results = []
    for h_type, count in rows:
        try:
            label_ar = HAZARD_LABELS_AR[HazardCategory(h_type)]
        except ValueError:
            label_ar = h_type
        results.append({"hazard_type": h_type, "label_ar": label_ar, "count": count})
    return results


def get_area_analytics(db: Session) -> List[Dict]:
    rows = (
        db.query(Report.area, func.count(Report.id))
        .group_by(Report.area)
        .order_by(func.count(Report.id).desc())
        .all()
    )
    return [{"area": area, "count": count} for area, count in rows]
