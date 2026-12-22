from enum import Enum
from typing import Dict, Set


class UserRole(str, Enum):
    CITIZEN = "citizen"
    REVIEWER = "reviewer"
    ADMIN = "admin"
    SYSTEM_ADMIN = "system_admin"


class HazardCategory(str, Enum):
    POTHOLE = "pothole"
    DAMAGED_ROAD_SURFACE = "damaged_road_surface"
    DAMAGED_SIDEWALK = "damaged_sidewalk"
    BLOCKED_SIDEWALK = "blocked_sidewalk"
    DAMAGED_TRAFFIC_SIGN = "damaged_traffic_sign"
    BROKEN_STREETLIGHT = "broken_streetlight"
    FALLEN_UTILITY_POLE = "fallen_utility_pole"
    EXPOSED_CABLE_OR_UTILITY = "exposed_cable_or_utility"
    ROAD_OBSTRUCTION = "road_obstruction"
    FLOODING_OR_WATER_ACCUMULATION = "flooding_or_water_accumulation"
    OTHER = "other"


class ReportSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNASSESSED = "unassessed"


class ReportStatus(str, Enum):
    SUBMITTED = "submitted"
    AI_PROCESSING = "ai_processing"
    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"
    CANCELLED = "cancelled"


CITIZEN_EDITABLE_STATUSES: Set[ReportStatus] = {
    ReportStatus.SUBMITTED,
    ReportStatus.PENDING_REVIEW,
}

CITIZEN_CANCELLABLE_STATUSES: Set[ReportStatus] = {
    ReportStatus.SUBMITTED,
    ReportStatus.AI_PROCESSING,
    ReportStatus.PENDING_REVIEW,
}

ALLOWED_STATUS_TRANSITIONS: Dict[ReportStatus, Set[ReportStatus]] = {
    ReportStatus.SUBMITTED: {
        ReportStatus.AI_PROCESSING,
        ReportStatus.PENDING_REVIEW,
        ReportStatus.CANCELLED,
    },
    ReportStatus.AI_PROCESSING: {
        ReportStatus.PENDING_REVIEW,
        ReportStatus.CANCELLED,
    },
    ReportStatus.PENDING_REVIEW: {
        ReportStatus.VERIFIED,
        ReportStatus.REJECTED,
        ReportStatus.DUPLICATE,
        ReportStatus.ASSIGNED,
        ReportStatus.CANCELLED,
    },
    ReportStatus.VERIFIED: {
        ReportStatus.ASSIGNED,
        ReportStatus.IN_PROGRESS,
        ReportStatus.RESOLVED,
        ReportStatus.DUPLICATE,
        ReportStatus.REJECTED,
    },
    ReportStatus.ASSIGNED: {
        ReportStatus.IN_PROGRESS,
        ReportStatus.VERIFIED,
        ReportStatus.RESOLVED,
        ReportStatus.REJECTED,
        ReportStatus.DUPLICATE,
    },
    ReportStatus.IN_PROGRESS: {
        ReportStatus.RESOLVED,
        ReportStatus.REJECTED,
        ReportStatus.ASSIGNED,
    },
    ReportStatus.RESOLVED: set(),
    ReportStatus.REJECTED: {ReportStatus.PENDING_REVIEW},
    ReportStatus.DUPLICATE: set(),
    ReportStatus.CANCELLED: set(),
}

HAZARD_LABELS_AR: Dict[HazardCategory, str] = {
    HazardCategory.POTHOLE: "حفرة في الطريق",
    HazardCategory.DAMAGED_ROAD_SURFACE: "تلف سطح الطريق",
    HazardCategory.DAMAGED_SIDEWALK: "رصيف متضرر",
    HazardCategory.BLOCKED_SIDEWALK: "رصيف مسدود",
    HazardCategory.DAMAGED_TRAFFIC_SIGN: "لافتة مرورية تالفة",
    HazardCategory.BROKEN_STREETLIGHT: "عمود إنارة معطل",
    HazardCategory.FALLEN_UTILITY_POLE: "عمود مرافق ساقط",
    HazardCategory.EXPOSED_CABLE_OR_UTILITY: "كابل كهرباء أو مرافق مكشوف",
    HazardCategory.ROAD_OBSTRUCTION: "عائق في الطريق",
    HazardCategory.FLOODING_OR_WATER_ACCUMULATION: "تجمع مياه أو غرق",
    HazardCategory.OTHER: "بلاغ طريق آخر",
}

PROTOTYPE_DISCLAIMER_AR = (
    "ملاحظة مهمة: منصة طريقك AI نموذج أولي مستقل (MVP)، ولا ترسل البلاغات للجهات الحكومية "
    "أو خدمات الطوارئ بشكل مباشر، ولا تضمن تنفيذ الإصلاحات."
)

PROTOTYPE_DISCLAIMER_EN = (
    "Independent prototype (MVP): Taree2ak AI does not submit reports to Egyptian government "
    "authorities, dispatch emergency services, or guarantee repairs."
)
