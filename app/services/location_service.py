import math
from typing import Optional

from app.core.constants import ReportStatus

EARTH_RADIUS_METERS = 6_371_000.0

_AREA_CENTERS = [
    ("Giza - El Haram", 29.987, 31.145, 7.0),
    ("Giza - Dokki", 30.038, 31.211, 4.0),
    ("Giza - Mohandessin", 30.056, 31.200, 3.5),
    ("Cairo - Zamalek", 30.062, 31.219, 2.5),
    ("Cairo - Downtown", 30.044, 31.235, 3.5),
    ("Cairo - Maadi", 29.960, 31.257, 5.5),
    ("Cairo - Nasr City", 30.051, 31.335, 6.5),
    ("Alexandria", 31.200, 29.918, 15.0),
]


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_METERS * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def is_inside_egypt(latitude: float, longitude: float) -> bool:
    return 22.0 <= latitude <= 31.7 and 24.7 <= longitude <= 36.9


def detect_area(latitude: float, longitude: float, address: Optional[str] = None) -> str:
    if address:
        low = address.lower()
        for name, token_list in [
            ("Giza - El Haram", ["haram", "الهرم", "talbeya", "الطالبية", "طالبية"]),
            ("Giza - Dokki", ["dokki", "الدقي"]),
            ("Giza - Mohandessin", ["mohandessin", "المهندسين"]),
            ("Cairo - Maadi", ["maadi", "المعادي"]),
            ("Cairo - Nasr City", ["nasr city", "مدينة نصر"]),
            ("Cairo - Zamalek", ["zamalek", "الزمالك"]),
            ("Cairo - Downtown", ["tahrir", "ramses", "downtown", "التحرير", "وسط البلد"]),
            ("Alexandria", ["alexandria", "الإسكندرية", "اسكندرية"]),
            ("Giza", ["giza", "الجيزة"]),
            ("Cairo", ["cairo", "القاهرة"]),
        ]:
            if any(t in low for t in token_list):
                return name
    best_name = "Egypt - Other" if is_inside_egypt(latitude, longitude) else "Outside Egypt"
    best_dist = float("inf")
    for name, clat, clon, radius_km in _AREA_CENTERS:
        dist_km = haversine_meters(latitude, longitude, clat, clon) / 1000.0
        if dist_km <= radius_km and dist_km < best_dist:
            best_dist = dist_km
            best_name = name
    return best_name


def round_approximate_coord(value: float, decimals: int = 3) -> float:
    """Privacy-safe coordinate rounding (~110m grid) for map summaries."""
    return round(value, decimals)


PUBLIC_MAP_VISIBLE_STATUSES = {
    ReportStatus.PENDING_REVIEW.value,
    ReportStatus.VERIFIED.value,
    ReportStatus.ASSIGNED.value,
    ReportStatus.IN_PROGRESS.value,
    ReportStatus.RESOLVED.value,
}
