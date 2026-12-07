import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..models.user import User
from ..models.student import StudentProfile
from ..models.password_reset_token import PasswordResetToken
from ..dto.auth import (
    RegisterRequest,
    LoginRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    Token,
    UserOut,
    UserProfileOut,
)
from ..dto.student import StudentProfileOut
from ..core.security import (
    hash_password,
    verify_password,
    create_access_token,
    generate_reset_token,
    hash_reset_token,
    get_current_user,
    set_session_cookie,
    clear_session_cookie,
)
from ..core.email import send_password_reset_email
from ...config import settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, response: Response, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(
        select(User).where((func.lower(User.email) == payload.email) | (User.username == payload.username))
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email or username already registered")

    user = User(
        username=payload.username,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        user_type=payload.user_type,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    set_session_cookie(response, user.id)
    return Token(access_token=create_access_token(user.id))


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(func.lower(User.email) == payload.email))
    user = result.scalar_one_or_none()

    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise invalid_credentials
    if not user.is_active or user.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive")

    set_session_cookie(response, user.id)
    return Token(access_token=create_access_token(user.id))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response):
    clear_session_cookie(response)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(func.lower(User.email) == payload.email))
    user = result.scalar_one_or_none()

    # Always respond the same way so we don't leak which emails are registered.
    if user is not None:
        raw_token = generate_reset_token()
        reset_token = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.reset_token_expire_minutes),
        )
        db.add(reset_token)
        await db.commit()

        reset_link = f"{settings.frontend_reset_url}?token={raw_token}"
        await asyncio.to_thread(send_password_reset_email, user.email, reset_link)

    return {"detail": "If that email is registered, a reset link has been sent."}


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    token_hash = hash_reset_token(payload.token)
    result = await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    reset_token = result.scalar_one_or_none()

    invalid_token = HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired token")
    if reset_token is None or reset_token.used_at is not None:
        raise invalid_token
    if reset_token.expires_at < datetime.now(timezone.utc):
        raise invalid_token

    user_result = await db.execute(select(User).where(User.id == reset_token.user_id))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise invalid_token

    user.password_hash = hash_password(payload.new_password)
    reset_token.used_at = datetime.now(timezone.utc)
    await db.commit()

    return {"detail": "Password has been reset."}


@router.get("/me", response_model=UserProfileOut)
async def get_profile(
    current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    profile = None
    if current_user.user_type.value == "student":
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.id)
        )
        profile = result.scalar_one_or_none()

    user_data = UserOut.model_validate(current_user).model_dump()
    profile_out = StudentProfileOut.model_validate(profile) if profile is not None else None
    return UserProfileOut(**user_data, student_profile=profile_out)
