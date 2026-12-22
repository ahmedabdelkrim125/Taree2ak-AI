from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import RefreshToken, User


def register_user(db: Session, full_name: str, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise ConflictError("Email is already registered", code="EMAIL_EXISTS")

    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(password),
        role=UserRole.CITIZEN.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _issue_token_pair(db: Session, user: User) -> dict:
    access_token, expires_in = create_access_token(user.id, user.role)
    refresh_token, jti, expires_at = create_refresh_token(user.id, user.role)
    db.add(RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at, revoked=False))
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": expires_in,
    }


def login_user(db: Session, email: str, password: str) -> dict:
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise UnauthorizedError("Account is disabled", code="ACCOUNT_DISABLED")
    return _issue_token_pair(db, user)


def refresh_tokens(db: Session, raw_refresh_token: str) -> dict:
    payload = decode_token(raw_refresh_token, expected_type="refresh")
    jti = payload.get("jti")
    user_id = payload.get("sub")
    if not jti:
        raise UnauthorizedError("Invalid refresh token", code="INVALID_TOKEN")

    record = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
    if not record or record.revoked:
        raise UnauthorizedError("Refresh token is invalid or revoked", code="TOKEN_REVOKED")

    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise UnauthorizedError("Refresh token expired", code="TOKEN_EXPIRED")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise UnauthorizedError("User account not available", code="UNAUTHORIZED")

    # Rotate: revoke old refresh token and issue a fresh pair
    record.revoked = True
    db.add(record)
    return _issue_token_pair(db, user)
