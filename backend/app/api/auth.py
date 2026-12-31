import hashlib
import hmac
import secrets
from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_current_user,
    hash_password,
    revoke_refresh_token,
    verify_password,
)
from app.database import get_db
from app.models.vault import RefreshToken, User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
limiter = Limiter(key_func=get_remote_address)


def _token_pair(db: Session, user_id: int) -> TokenResponse:
    refresh = create_refresh_token(db, user_id)
    return TokenResponse(access_token=create_access_token(user_id),
                         refresh_token=refresh)


@router.post("/register", response_model=UserResponse, status_code=201)
@limiter.limit("5/minute")
def register(request: Request, response: Response, payload: RegisterRequest,
             db: Session = Depends(get_db)):
    if db.query(User.id).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")
    if len(payload.password) < 12:
        raise HTTPException(status_code=422,
                            detail="Password must be at least 12 characters.")
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
def login(request: Request, response: Response, payload: LoginRequest,
          db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    now = datetime.now(timezone.utc)
    if user and user.locked_until:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise HTTPException(status_code=429,
                                detail="Too many failed logins. Try again later.")

    if not user or not verify_password(
        payload.password, user.password_hash if user else ""
    ):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.login_lockout_attempts:
                from datetime import timedelta
                user.locked_until = now + timedelta(
                    minutes=settings.login_lockout_minutes
                )
            db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    user.failed_login_attempts = 0
    user.locked_until = None
    tokens = _token_pair(db, user.id)
    db.commit()
    return tokens


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(payload.refresh_token.encode("utf-8")).hexdigest()
    stored = db.query(RefreshToken).filter(
        RefreshToken.token_hash == token_hash,
        RefreshToken.revoked_at.is_(None),
    ).first()
    if not stored:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        stored.revoked_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    user = db.get(User, stored.user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    stored.revoked_at = datetime.now(timezone.utc)
    tokens = _token_pair(db, user.id)
    db.commit()
    return tokens


@router.post("/logout")
def logout(payload: LogoutRequest, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    if not revoke_refresh_token(db, payload.refresh_token, user.id):
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    db.commit()
    return {"status": "logged_out"}


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user
