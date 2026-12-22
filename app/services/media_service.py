import io
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.constants import UserRole
from app.core.exceptions import (
    BadRequestError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    UnprocessableError,
    UnsupportedMediaTypeError,
)
from app.models.media import Media

_MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

_FORMAT_TO_MIME = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


def get_storage_root() -> Path:
    settings = get_settings()
    root = Path(settings.media_storage_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


async def save_uploaded_image(
    db: Session,
    user_id: str,
    file: UploadFile,
    purpose: str = "hazard_report",
) -> Media:
    settings = get_settings()
    if not file.filename:
        raise BadRequestError("Missing filename", code="INVALID_FILE")

    declared_mime = (file.content_type or "").lower().strip()
    if declared_mime not in settings.allowed_image_mime_types:
        raise UnsupportedMediaTypeError(
            f"Unsupported media type '{declared_mime}'. Allowed: {', '.join(settings.allowed_image_mime_types)}"
        )

    raw = await file.read()
    if not raw:
        raise BadRequestError("Uploaded file is empty", code="EMPTY_FILE")
    if len(raw) > settings.max_upload_size_bytes:
        raise PayloadTooLargeError(
            f"File exceeds maximum allowed size of {settings.max_upload_size_bytes} bytes"
        )

    # Verify actual image binary content & dimensions with Pillow (defeats spoofed MIME)
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw)) as img:
            width, height = img.size
            detected_format = (img.format or "").upper()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise UnprocessableError("File content is not a valid supported image", code="INVALID_IMAGE") from exc

    actual_mime = _FORMAT_TO_MIME.get(detected_format)
    if not actual_mime or actual_mime not in settings.allowed_image_mime_types:
        raise UnsupportedMediaTypeError("Image format does not match allowed image types")

    if width > settings.max_image_dimension or height > settings.max_image_dimension:
        raise UnprocessableError(
            f"Image dimensions exceed {settings.max_image_dimension}x{settings.max_image_dimension}px",
            code="IMAGE_TOO_LARGE_DIMENSIONS",
        )

    ext = _MIME_TO_EXT[actual_mime]
    storage_key = f"{uuid4().hex}{ext}"
    dest = get_storage_root() / storage_key
    dest.write_bytes(raw)

    media = Media(
        user_id=user_id,
        storage_key=storage_key,
        mime_type=actual_mime,
        size_bytes=len(raw),
        width=width,
        height=height,
        purpose=purpose or "hazard_report",
        status="uploaded",
    )
    db.add(media)
    db.commit()
    db.refresh(media)
    return media


def get_media_for_user(db: Session, media_id: str, user_id: str, role: str) -> Media:
    media = db.query(Media).filter(Media.id == media_id).first()
    if not media:
        raise NotFoundError("Media not found", code="MEDIA_NOT_FOUND")
    if role not in {UserRole.REVIEWER.value, UserRole.ADMIN.value, UserRole.SYSTEM_ADMIN.value}:
        if media.user_id != user_id:
            raise ForbiddenError("You do not have access to this media item")
    return media


def resolve_media_path(media: Media) -> Path:
    root = get_storage_root().resolve()
    candidate = (root / media.storage_key).resolve()
    if root not in candidate.parents:
        raise ForbiddenError("Invalid media path")
    if not candidate.exists():
        raise NotFoundError("Stored media file not found", code="MEDIA_FILE_MISSING")
    return candidate
