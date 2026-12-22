import re
from typing import Optional, Tuple

from app.core.constants import HazardCategory, ReportSeverity

# Patterns indicating potential prompt injection attempts
_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?",
    r"system\s+prompt",
    r"act\s+as\s+(an?\s+)?admin",
    r"mark\s+(this\s+)?report\s+as\s+(verified|resolved)",
    r"تجاهل\s+(كل\s+)?التعليمات",
    r"اعمل\s+نفسك\s+ادمن",
]

# Immediate danger keywords (Arabic + Egyptian dialect + English)
_IMMEDIATE_DANGER_KEYWORDS = [
    "سلك كهربا",
    "كابل مكشوف",
    "كابل كهرباء",
    "سلك عاري",
    "سلك حي",
    "ماس كهربا",
    "عمود واقع",
    "عمود وقع",
    "عمود مائل",
    "انهيار",
    "مبنى منهار",
    "كوبري متصدع",
    "تسريب غاز",
    "ريحة غاز",
    "حريق",
    "نار",
    "غرق",
    "بلاعة مفتوحة",
    "بالوعة مفتوحة",
    "live cable",
    "exposed cable",
    "live wire",
    "electric",
    "electrocution",
    "collapsed",
    "collapse",
    "fallen utility pole",
    "fallen pole",
    "gas leak",
    "fire",
    "open manhole",
]

IMMEDIATE_DANGER_NOTICE_AR = (
    "تحذير سلامة فوري: من فضلك لا تقترب من هذا الخطر أو تلمسه. "
    "إذا كان هناك خطر مباشر على الأرواح، يُرجى التواصل فوراً مع الجهات المختصة أو الطوارئ "
    "(مثل الإسعاف 123 أو النجدة 122 أو طوارئ الكهرباء 121). "
    "ملاحظة: نظام طريقك AI لا يتواصل نيابةً عنك مع أي جهة طوارئ أو حكومية."
)


def sanitize_user_text(text: str) -> str:
    """Strip control characters and neutralize basic prompt-injection markers."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    cleaned = " ".join(cleaned.split())
    return cleaned[:2000]


def detect_prompt_injection(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pat, lowered) for pat in _INJECTION_PATTERNS)


def detect_immediate_danger(text: str, hazard_type: Optional[HazardCategory] = None) -> Tuple[bool, Optional[str]]:
    lowered = text.lower()
    if hazard_type in {HazardCategory.EXPOSED_CABLE_OR_UTILITY, HazardCategory.FALLEN_UTILITY_POLE}:
        return True, IMMEDIATE_DANGER_NOTICE_AR
    for kw in _IMMEDIATE_DANGER_KEYWORDS:
        if kw in lowered:
            return True, IMMEDIATE_DANGER_NOTICE_AR
    return False, None


def apply_severity_rules(
    hazard_type: Optional[HazardCategory],
    ai_suggested: ReportSeverity,
    text: str,
) -> ReportSeverity:
    """Deterministic backend rules layer overriding raw LLM suggestions (RFC Section 6.6)."""
    is_danger, _ = detect_immediate_danger(text, hazard_type)
    if is_danger:
        return ReportSeverity.CRITICAL

    if hazard_type in {
        HazardCategory.POTHOLE,
        HazardCategory.ROAD_OBSTRUCTION,
        HazardCategory.FLOODING_OR_WATER_ACCUMULATION,
    }:
        if ai_suggested in {ReportSeverity.HIGH, ReportSeverity.CRITICAL}:
            return ReportSeverity.HIGH
        return ReportSeverity.MEDIUM

    if hazard_type in {
        HazardCategory.DAMAGED_ROAD_SURFACE,
        HazardCategory.DAMAGED_TRAFFIC_SIGN,
        HazardCategory.BROKEN_STREETLIGHT,
        HazardCategory.BLOCKED_SIDEWALK,
    }:
        return ReportSeverity.MEDIUM

    if hazard_type == HazardCategory.DAMAGED_SIDEWALK:
        return ai_suggested if ai_suggested in {ReportSeverity.LOW, ReportSeverity.MEDIUM, ReportSeverity.HIGH} else ReportSeverity.MEDIUM

    return ReportSeverity.UNASSESSED if ai_suggested == ReportSeverity.UNASSESSED else ReportSeverity.LOW
