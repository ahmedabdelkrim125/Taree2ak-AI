import json
from typing import Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.constants import ReportStatus
from app.models.report import Report
from app.services.ai.embeddings import compute_embedding, cosine_similarity
from app.services.location_service import haversine_meters


def find_duplicate_candidates(
    db: Session,
    description: str,
    latitude: float,
    longitude: float,
    hazard_type: Optional[str] = None,
    radius_meters: int = 300,
    exclude_report_id: Optional[str] = None,
    limit: int = 5,
) -> List[Dict]:
    """
    Hybrid geographic proximity (Haversine; PostGIS ST_DWithin in Postgres prod)
    + semantic cosine similarity (hashed bilingual vector; pgvector in Postgres prod).
    Never automatically merges reports (RFC Section 6.5).
    """
    query_vec = compute_embedding(description)
    reports = (
        db.query(Report)
        .options(joinedload(Report.location))
        .filter(Report.status != ReportStatus.CANCELLED.value)
        .all()
    )

    candidates: List[Dict] = []
    for rep in reports:
        if exclude_report_id and rep.id == exclude_report_id:
            continue
        if not rep.location:
            continue
        dist = haversine_meters(latitude, longitude, rep.location.latitude, rep.location.longitude)
        if dist > radius_meters:
            continue

        rep_vec = []
        if rep.embedding_json:
            try:
                rep_vec = json.loads(rep.embedding_json)
            except (ValueError, TypeError):
                rep_vec = []
        if not rep_vec:
            rep_vec = compute_embedding(f"{rep.title} {rep.description}")

        sim = cosine_similarity(query_vec, rep_vec)
        proximity_score = max(0.0, 1.0 - (dist / max(radius_meters, 1)))
        cat_bonus = 0.12 if (hazard_type and rep.hazard_type == hazard_type) else 0.0
        combined = min(1.0, 0.55 * sim + 0.33 * proximity_score + cat_bonus)

        if combined >= 0.35 or sim >= 0.30 or (hazard_type and rep.hazard_type == hazard_type and dist <= 150):
            reasons = []
            if dist <= 150:
                reasons.append(f"Nearby ({int(round(dist))}m)")
            else:
                reasons.append(f"Within radius ({int(round(dist))}m)")
            if hazard_type and rep.hazard_type == hazard_type:
                reasons.append("same hazard category")
            if sim >= 0.45:
                reasons.append("strong semantic match")
            elif sim >= 0.25:
                reasons.append("similar description")

            candidates.append(
                {
                    "report_id": rep.public_reference,
                    "hazard_type": rep.hazard_type,
                    "status": rep.status,
                    "distance_meters": round(dist, 1),
                    "similarity_score": round(sim, 3),
                    "combined_score": round(combined, 3),
                    "reason": " — ".join(reasons),
                }
            )

    candidates.sort(key=lambda item: item["combined_score"], reverse=True)
    return candidates[:limit]
