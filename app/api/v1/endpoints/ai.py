import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.constants import UserRole
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.ai import AIAnalysis
from app.models.user import User
from app.schemas.ai import AnalyzeImageRequest, ImageAnalysisOut, VisualObservation
from app.schemas.common import APIResponse
from app.services import media_service, report_service
from app.services.ai.vision_provider import analyze_image_file

router = APIRouter(prefix="/ai", tags=["AI"])


@router.post("/analyze-image", response_model=APIResponse[ImageAnalysisOut])
def analyze_image(
    payload: AnalyzeImageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    media = media_service.get_media_for_user(db, payload.media_id, current_user.id, current_user.role)
    file_path = media_service.resolve_media_path(media)

    linked_report_id = None
    if payload.report_id:
        report = report_service.get_report_by_identifier(db, payload.report_id)
        report_service.ensure_report_read_access(report, current_user)
        linked_report_id = report.id

    result = analyze_image_file(file_path, context=payload.context)
    result_dict = {
        "observations": result.observations,
        "summary": result.summary,
        "limitations": result.limitations,
        "metrics": result.metrics,
    }

    record = AIAnalysis(
        report_id=linked_report_id,
        media_id=media.id,
        user_id=current_user.id,
        analysis_type="vision",
        model_name=result.model_name,
        model_version=result.model_version,
        status="completed",
        result_json=json.dumps(result_dict),
        requires_human_review=True,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return APIResponse(
        data=ImageAnalysisOut(
            analysis_id=record.id,
            media_id=record.media_id,
            model_name=record.model_name,
            model_version=record.model_version,
            status=record.status,
            observations=[VisualObservation(**o) for o in result.observations],
            summary=result.summary,
            requires_human_review=True,
            limitations=result.limitations,
            metrics=result.metrics,
            created_at=record.created_at,
        ),
        message="Assistive image analysis completed (human review required)",
    )


@router.get("/analyses/{analysis_id}", response_model=APIResponse[ImageAnalysisOut])
def get_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(AIAnalysis).filter(AIAnalysis.id == analysis_id).first()
    if not record:
        raise NotFoundError("AI analysis not found", code="ANALYSIS_NOT_FOUND")
    if current_user.role not in {UserRole.REVIEWER.value, UserRole.ADMIN.value, UserRole.SYSTEM_ADMIN.value}:
        if record.user_id != current_user.id:
            raise ForbiddenError("You do not have access to this AI analysis")

    parsed = json.loads(record.result_json)
    return APIResponse(
        data=ImageAnalysisOut(
            analysis_id=record.id,
            media_id=record.media_id,
            model_name=record.model_name,
            model_version=record.model_version,
            status=record.status,
            observations=[VisualObservation(**o) for o in parsed.get("observations", [])],
            summary=parsed.get("summary", ""),
            requires_human_review=record.requires_human_review,
            limitations=parsed.get("limitations", []),
            metrics=parsed.get("metrics", {}),
            created_at=record.created_at,
        )
    )
