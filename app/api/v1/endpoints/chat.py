import json

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.chat import (
    ChatMessageIn,
    ChatMessageOut,
    ChatMessageReply,
    ChatSessionCreate,
    ChatSessionOut,
)
from app.schemas.common import APIResponse, PaginatedData
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/sessions", response_model=APIResponse[ChatSessionOut], status_code=status.HTTP_201_CREATED)
def create_chat_session(
    payload: ChatSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = chat_service.create_session(db, current_user, payload.title)
    return APIResponse(
        data=ChatSessionOut(
            session_id=session.id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            is_archived=session.is_archived,
        ),
        message="Chat session created",
    )


@router.get("/sessions", response_model=APIResponse[PaginatedData[ChatSessionOut]])
def list_chat_sessions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = chat_service.list_sessions(db, current_user, page, page_size)
    return APIResponse(
        data=PaginatedData(
            items=[
                ChatSessionOut(
                    session_id=s.id,
                    title=s.title,
                    created_at=s.created_at,
                    updated_at=s.updated_at,
                    is_archived=s.is_archived,
                )
                for s in items
            ],
            page=page,
            page_size=page_size,
            total=total,
        )
    )


@router.get("/sessions/{session_id}", response_model=APIResponse[ChatSessionOut])
def get_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = chat_service.get_session(db, session_id, current_user, owner_only=False)
    return APIResponse(
        data=ChatSessionOut(
            session_id=session.id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            is_archived=session.is_archived,
        )
    )


@router.post("/sessions/{session_id}/messages", response_model=APIResponse[ChatMessageReply])
def send_chat_message(
    session_id: str,
    payload: ChatMessageIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = chat_service.get_session(db, session_id, current_user, owner_only=True)
    result = chat_service.process_chat_message(db, session, current_user, payload)
    return APIResponse(data=ChatMessageReply(**result))


@router.get("/sessions/{session_id}/messages", response_model=APIResponse[PaginatedData[ChatMessageOut]])
def list_chat_messages(
    session_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = chat_service.get_session(db, session_id, current_user, owner_only=False)
    items, total = chat_service.list_messages(db, session.id, page, page_size)
    out = []
    for m in items:
        meta = None
        if m.metadata_json:
            try:
                meta = json.loads(m.metadata_json)
            except ValueError:
                meta = None
        out.append(
            ChatMessageOut(
                message_id=m.id,
                sender=m.sender,
                content=m.content,
                created_at=m.created_at,
                metadata=meta,
            )
        )
    return APIResponse(data=PaginatedData(items=out, page=page, page_size=page_size, total=total))


@router.delete("/sessions/{session_id}", response_model=APIResponse[dict])
def archive_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = chat_service.get_session(db, session_id, current_user, owner_only=True)
    chat_service.archive_session(db, session)
    return APIResponse(data={"session_id": session.id, "archived": True}, message="Session archived")
