"""
backend/deps.py — FastAPI dependency injection helpers.

Exports
-------
  DBSession     — async SQLAlchemy session (injected via Annotated)
  CurrentUser   — authenticated User ORM object (or raises 401)
  JWT_SECRET    — loaded from env
  JWT_ALGORITHM — HS256
"""
from __future__ import annotations

import os
from typing import Annotated, AsyncGenerator

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import AsyncSessionLocal
from backend.models import User

# ─────────────────────────────────────────────────────────────────────────────
# JWT config
# ─────────────────────────────────────────────────────────────────────────────

JWT_SECRET:    str = os.getenv("JWT_SECRET", "change-me-in-production-please")
JWT_ALGORITHM: str = "HS256"

_bearer = HTTPBearer(auto_error=False)


# ─────────────────────────────────────────────────────────────────────────────
# DB session dependency
# ─────────────────────────────────────────────────────────────────────────────

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            yield session


DBSession = Annotated[AsyncSession, Depends(get_db)]


# ─────────────────────────────────────────────────────────────────────────────
# Current user dependency
# ─────────────────────────────────────────────────────────────────────────────

async def _get_current_user(
    db:          AsyncSession                              = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None       = Depends(_bearer),
) -> User:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id: int = int(payload["sub"])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user   = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return user


CurrentUser = Annotated[User, Depends(_get_current_user)]
