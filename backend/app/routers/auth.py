from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas import AuthSessionOut, DemoSwitchRequest, LoginRequest, UserOut
from app.security import (
    clear_session_cookie,
    create_session_token,
    enforce_auth_rate_limit,
    get_current_user,
    set_session_cookie,
    verify_password,
)
from app.services.seed import DEMO_USERS

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _demo_accounts_payload() -> list[dict[str, str | list[str]]]:
    if not get_settings().demo_mode:
        return []
    return [
        {
            "email": u["email"],
            "full_name": u["full_name"],
            "role": u["role"],
            "allowed_departments": u["allowed_departments"],
        }
        for u in DEMO_USERS
    ]


@router.get("/config")
async def get_auth_config() -> dict:
    settings = get_settings()
    return {
        "demo_mode": settings.demo_mode,
        "demo_accounts": _demo_accounts_payload(),
    }


@router.post("/login", response_model=AuthSessionOut, dependencies=[Depends(enforce_auth_rate_limit)])
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthSessionOut:
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_session_token(user)
    set_session_cookie(response, token)
    return AuthSessionOut(
        user=UserOut.model_validate(user),
        demo_mode=get_settings().demo_mode,
        demo_accounts=_demo_accounts_payload(),
    )


@router.post(
    "/demo-switch",
    response_model=AuthSessionOut,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def demo_switch(
    payload: DemoSwitchRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthSessionOut:
    settings = get_settings()
    if not settings.demo_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo role switcher is disabled.",
        )

    allowed_demo_emails = {u["email"] for u in DEMO_USERS}
    target_email = payload.email.lower()
    if target_email not in allowed_demo_emails:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Requested account is not a seeded demo account.",
        )

    result = await db.execute(select(User).where(User.email == target_email))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demo account not found.",
        )

    token = create_session_token(user)
    set_session_cookie(response, token)
    return AuthSessionOut(
        user=UserOut.model_validate(user),
        demo_mode=settings.demo_mode,
        demo_accounts=_demo_accounts_payload(),
    )


@router.post("/logout")
async def logout(response: Response) -> dict[str, str]:
    clear_session_cookie(response)
    return {"status": "signed_out"}


@router.get("/me", response_model=AuthSessionOut)
async def get_me(user: User = Depends(get_current_user)) -> AuthSessionOut:
    return AuthSessionOut(
        user=UserOut.model_validate(user),
        demo_mode=get_settings().demo_mode,
        demo_accounts=_demo_accounts_payload(),
    )
