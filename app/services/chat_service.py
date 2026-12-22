import json
from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import ChatMessageIn
from app.services.ai.llm_provider import get_llm_provider
from app.services.ai.rag import retrieve_relevant_docs
from app.services.ai.safety import IMMEDIATE_DANGER_NOTICE_AR
from app.services.duplicate_service import find_duplicate_candidates


def create_session(db: Session, user: User, title: str) -> ChatSession:
    session = ChatSession(user_id=user.id, title=title.strip())
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def list_sessions(db: Session, user: User, page: int = 1, page_size: int = 20) -> Tuple[List[ChatSession], int]:
    q = db.query(ChatSession).filter(ChatSession.user_id == user.id, ChatSession.is_archived == False)  # noqa: E712
    total = q.count()
    items = (
        q.order_by(ChatSession.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def get_session(db: Session, session_id: str, user: User, owner_only: bool = False) -> ChatSession:
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    if not session:
        raise NotFoundError("Chat session not found", code="SESSION_NOT_FOUND")
    if owner_only:
        if session.user_id != user.id:
            raise ForbiddenError("Only the session owner can perform this action")
    else:
        if session.user_id != user.id and user.role not in {UserRole.ADMIN.value, UserRole.SYSTEM_ADMIN.value}:
            raise ForbiddenError("You do not have access to this chat session")
    return session


def archive_session(db: Session, session: ChatSession) -> None:
    session.is_archived = True
    db.add(session)
    db.commit()


def list_messages(db: Session, session_id: str, page: int = 1, page_size: int = 20) -> Tuple[List[ChatMessage], int]:
    q = db.query(ChatMessage).filter(ChatMessage.session_id == session_id)
    total = q.count()
    items = (
        q.order_by(ChatMessage.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def process_chat_message(db: Session, session: ChatSession, user: User, payload: ChatMessageIn) -> Dict[str, Any]:
    state: Dict[str, Any] = {}
    try:
        state = json.loads(session.state_json or "{}")
    except (ValueError, TypeError):
        state = {}

    # Persist citizen message first
    citizen_msg = ChatMessage(
        session_id=session.id,
        sender="citizen",
        content=payload.message.strip(),
        metadata_json=json.dumps(
            {
                "attachment_ids": payload.attachment_ids,
                "location": payload.location.model_dump() if payload.location else None,
            }
        ),
    )
    db.add(citizen_msg)
    db.flush()

    if payload.location:
        state["location"] = payload.location.model_dump()
    if payload.attachment_ids:
        existing_att = list(state.get("attachment_ids", []))
        for aid in payload.attachment_ids:
            if aid not in existing_att:
                existing_att.append(aid)
        state["attachment_ids"] = existing_att

    rag_sources = retrieve_relevant_docs(db, payload.message, top_k=2)
    provider = get_llm_provider()
    extracted, reply_text = provider.analyze_turn(
        user_message=payload.message,
        session_state=state,
        has_location=bool(state.get("location")),
        has_attachments=bool(state.get("attachment_ids")),
        rag_sources=rag_sources,
    )

    if extracted.hazard_type:
        state["hazard_type"] = extracted.hazard_type.value
    if extracted.description:
        state["description"] = extracted.description
    if extracted.location_text:
        state["location_text"] = extracted.location_text
    if extracted.suggested_severity:
        state["suggested_severity"] = extracted.suggested_severity.value

    possible_duplicates: List[Dict[str, Any]] = []
    if state.get("location") and state.get("description"):
        loc = state["location"]
        possible_duplicates = find_duplicate_candidates(
            db=db,
            description=state["description"],
            latitude=loc["latitude"],
            longitude=loc["longitude"],
            hazard_type=state.get("hazard_type"),
            radius_meters=500,
        )

    draft_summary = None
    if state.get("hazard_type"):
        draft_summary = {
            "hazard_type": state["hazard_type"],
            "description": state.get("description"),
            "location_text": state.get("location_text"),
            "location": state.get("location"),
            "attachment_ids": state.get("attachment_ids", []),
            "suggested_severity": state.get("suggested_severity", "unassessed"),
            "ready_to_submit": not extracted.missing_fields or extracted.intent == "confirm_report",
        }

    if extracted.intent == "confirm_report" and draft_summary:
        next_action = "ready_to_create_report"
    elif extracted.missing_fields:
        next_action = "collect_information"
    elif extracted.intent == "report_hazard":
        next_action = "confirm_draft"
    else:
        next_action = "none"

    safety_notice = IMMEDIATE_DANGER_NOTICE_AR if extracted.immediate_danger else None

    assistant_msg = ChatMessage(
        session_id=session.id,
        sender="assistant",
        content=reply_text,
        metadata_json=json.dumps(
            {
                "intent": extracted.intent,
                "missing_fields": extracted.missing_fields,
                "next_action": next_action,
                "immediate_danger": extracted.immediate_danger,
                "ai_mode": provider.mode_name,
            }
        ),
    )
    db.add(assistant_msg)
    session.state_json = json.dumps(state, ensure_ascii=False)
    db.add(session)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "message_id": assistant_msg.id,
        "reply": reply_text,
        "intent": extracted.intent,
        "missing_fields": extracted.missing_fields,
        "next_action": next_action,
        "draft_report_id": None,
        "extracted": extracted,
        "draft_summary": draft_summary,
        "possible_duplicates": possible_duplicates,
        "safety_notice": safety_notice,
        "sources": rag_sources if extracted.intent == "general_question" else [],
        "ai_mode": provider.mode_name,
    }
