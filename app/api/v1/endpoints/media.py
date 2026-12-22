from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.schemas.media import MediaMetadataOut, MediaUploadOut
from app.services import media_service

router = APIRouter(prefix="/media", tags=["Media"])


@router.post("/upload", response_model=APIResponse[MediaUploadOut], status_code=status.HTTP_201_CREATED)
async def upload_media(
    file: UploadFile = File(...),
    purpose: str = Form("hazard_report"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    media = await media_service.save_uploaded_image(db, current_user.id, file, purpose=purpose)
    return APIResponse(
        data=MediaUploadOut(
            media_id=media.id,
            mime_type=media.mime_type,
            size_bytes=media.size_bytes,
            width=media.width,
            height=media.height,
            status=media.status,
        ),
        message="Image uploaded securely",
    )


@router.get("/{media_id}", response_model=APIResponse[MediaMetadataOut])
def get_media_metadata(
    media_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    media = media_service.get_media_for_user(db, media_id, current_user.id, current_user.role)
    return APIResponse(
        data=MediaMetadataOut(
            media_id=media.id,
            mime_type=media.mime_type,
            size_bytes=media.size_bytes,
            width=media.width,
            height=media.height,
            purpose=media.purpose,
            status=media.status,
            created_at=media.created_at,
        )
    )
