from datetime import datetime

from pydantic import BaseModel


class MediaUploadOut(BaseModel):
    media_id: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    status: str


class MediaMetadataOut(BaseModel):
    media_id: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    purpose: str
    status: str
    created_at: datetime
