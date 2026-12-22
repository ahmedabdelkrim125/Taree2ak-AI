from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.constants import UserRole
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenData, UserProfile
from app.schemas.common import APIResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=APIResponse[UserProfile], status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = auth_service.register_user(db, payload.full_name, payload.email, payload.password)
    return APIResponse(
        data=UserProfile(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=UserRole(user.role),
            created_at=user.created_at,
        ),
        message="Account created successfully",
    )


@router.post("/login", response_model=APIResponse[TokenData])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    tokens = auth_service.login_user(db, payload.email, payload.password)
    return APIResponse(data=TokenData(**tokens), message="Signed in successfully")


@router.post("/refresh", response_model=APIResponse[TokenData])
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    tokens = auth_service.refresh_tokens(db, payload.refresh_token)
    return APIResponse(data=TokenData(**tokens), message="Token refreshed successfully")


@router.get("/me", response_model=APIResponse[UserProfile])
def me(current_user: User = Depends(get_current_user)):
    return APIResponse(
        data=UserProfile(
            id=current_user.id,
            full_name=current_user.full_name,
            email=current_user.email,
            role=UserRole(current_user.role),
            created_at=current_user.created_at,
        )
    )
