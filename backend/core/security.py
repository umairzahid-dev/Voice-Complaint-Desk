from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlmodel import Session

from core.config import settings
from database.session import get_session
from models import SupportUser


password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_access_token(user: SupportUser) -> tuple[str, int]:
    if not settings.support_jwt_secret:
        raise RuntimeError("SUPPORT_JWT_SECRET is not configured.")

    expires_in = settings.support_token_expire_minutes * 60
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    token = jwt.encode(
        {"sub": str(user.id), "role": user.role, "exp": expires_at},
        settings.support_jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    return token, expires_in


def get_current_support_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> SupportUser:
    unauthorized = HTTPException(
        status_code=401,
        detail="A valid support login is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or not settings.support_jwt_secret:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.support_jwt_secret.get_secret_value(),
            algorithms=["HS256"],
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized from None

    user = session.get(SupportUser, user_id)
    if user is None or not user.is_active or user.role not in {"agent", "supervisor"}:
        raise unauthorized
    return user
