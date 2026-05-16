"""
routers/auth.py — Telegram Mini App authentication.

POST /auth/telegram   Validate initData → upsert User → return JWT
GET  /auth/me         Return current authenticated user
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from backend.deps import CurrentUser, DBSession
from backend.models import User, UserStats
from backend.schemas import TelegramAuthRequest, TokenOut, UserOut
from backend.services.telegram import create_access_token, validate_init_data

router = APIRouter()


# ─────────────────────────────────────────────────────────────────────────────
# POST /auth/telegram
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/telegram",
    response_model=TokenOut,
    summary="Authenticate via Telegram WebApp initData",
)
async def auth_telegram(
    body: TelegramAuthRequest,
    db:   DBSession,
) -> TokenOut:
    """
    Validates the Telegram WebApp initData string, upserts the user record,
    and returns a signed JWT access token.
    """
    user_data = validate_init_data(body.init_data)

    telegram_id: int = int(user_data["id"])

    # ── Upsert user ─────────────────────────────────────────────────────────
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user   = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)

    if user is None:
        user = User(
            telegram_id       = telegram_id,
            telegram_username = user_data.get("username"),
            telegram_first    = user_data.get("first_name"),
            telegram_last     = user_data.get("last_name"),
            telegram_photo    = user_data.get("photo_url"),
            display_name      = _build_display_name(user_data),
            language_code     = user_data.get("language_code"),
            created_at        = now,
            updated_at        = now,
        )
        db.add(user)
        await db.flush()   # get user.id

        # Bootstrap stats row
        stats = UserStats(user_id=user.id)
        db.add(stats)
        await db.flush()
    else:
        # Refresh Telegram profile fields that may change
        user.telegram_username = user_data.get("username")
        user.telegram_first    = user_data.get("first_name")
        user.telegram_last     = user_data.get("last_name")
        user.telegram_photo    = user_data.get("photo_url")
        user.display_name      = user.display_name or _build_display_name(user_data)
        user.updated_at        = now

    token = create_access_token(user.id)

    return TokenOut(
        access_token = token,
        user         = UserOut.model_validate(user),
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /auth/me
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserOut,
    summary="Return the currently authenticated user",
)
async def get_me(current_user: CurrentUser) -> UserOut:
    return UserOut.model_validate(current_user)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _build_display_name(user_data: dict) -> str | None:
    parts = [user_data.get("first_name", ""), user_data.get("last_name", "")]
    name  = " ".join(p for p in parts if p).strip()
    return name or user_data.get("username") or None
