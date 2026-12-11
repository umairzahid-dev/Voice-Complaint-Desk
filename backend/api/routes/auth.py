from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from core.security import create_access_token, get_current_support_user, verify_password
from database.session import get_session
from models import SupportUser
from schemas.support import SupportLoginRequest, SupportLoginResponse, SupportUserResponse


router = APIRouter(prefix="/api/support", tags=["support-auth"])


@router.post("/login", response_model=SupportLoginResponse)
def login(
    request: SupportLoginRequest,
    session: Session = Depends(get_session),
) -> SupportLoginResponse:
    email = str(request.email).strip().lower()
    user = session.exec(
        select(SupportUser).where(SupportUser.email == email)
    ).first()
    if user is None or not user.is_active or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    try:
        token, expires_in = create_access_token(user)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Support login is not configured on this server.") from exc
    return SupportLoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=SupportUserResponse.model_validate(user),
    )


@router.get("/me", response_model=SupportUserResponse)
def who_am_i(user: SupportUser = Depends(get_current_support_user)) -> SupportUser:
    return SupportUserResponse.model_validate(user)
