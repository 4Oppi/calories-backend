"""
backend/main.py — FastAPI application entry point.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers import auth, gamification, meals, profile, scan, telegram_bot

app = FastAPI(
    title="NutriOS API",
    description="Calorie Tracker Telegram Mini App Backend",
    version="1.0.0",
)

# ── CORS ────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://web.telegram.org",
        "https://*.vercel.app",
        "http://localhost:3000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ─────────────────────────────────────────────────────────────────
app.include_router(auth.router,          prefix="/auth",          tags=["auth"])
app.include_router(meals.router,         prefix="/meals",         tags=["meals"])
app.include_router(scan.router,          prefix="/scan",          tags=["scan"])
app.include_router(profile.router,       prefix="/profile",       tags=["profile"])
app.include_router(gamification.router,  prefix="/gamification",  tags=["gamification"])
app.include_router(telegram_bot.router,  prefix="/bot",           tags=["bot"])


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
