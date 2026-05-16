"""
backend/routers/telegram_bot.py — Telegram bot webhook endpoint.
"""
from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter()


@router.post("/webhook")
async def telegram_webhook(request: Request) -> dict[str, bool]:
    """Receive Telegram updates via webhook."""
    data = await request.json()
    # TODO: route to aiogram dispatcher if needed
    return {"ok": True}
