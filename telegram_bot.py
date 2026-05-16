"""
routers/scan.py — Food photo analysis endpoints.

POST /scan/analyze   Upload an image → Gemini AI → nutrition data
GET  /scan/recent    Return last 20 unique foods the user has logged
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, UploadFile, status
from sqlalchemy import desc, select

from backend.deps import CurrentUser, DBSession
from backend.models import Meal
from backend.schemas import RecentScanOut, ScanResult
from backend.services.gemini_service import gemini_service

router = APIRouter()

_ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif", "image/heic"}
_MAX_BYTES    = 20 * 1024 * 1024  # 20 MB


# ─────────────────────────────────────────────────────────────────────────────
# POST /scan/analyze
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/analyze",
    response_model=ScanResult,
    summary="Analyse a food photo with Gemini AI",
)
async def analyze_food(
    file:         UploadFile,
    current_user: CurrentUser,
    db:           DBSession,
) -> ScanResult:
    # ── Validate upload ──────────────────────────────────────────────────────
    mime = (file.content_type or "").lower()
    if mime not in _ALLOWED_MIME:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type: {mime}. Send JPEG, PNG, or WebP.",
        )

    image_bytes = await file.read()
    if len(image_bytes) > _MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image too large — maximum 20 MB.",
        )

    # ── Call Gemini ──────────────────────────────────────────────────────────
    result = await gemini_service.analyze_image(image_bytes, mime_type=mime)

    return ScanResult(
        food_name        = result.food_name,
        calories         = result.calories,
        protein_g        = result.protein_g,
        carbs_g          = result.carbs_g,
        fat_g            = result.fat_g,
        fiber_g          = result.fiber_g,
        serving_g        = result.serving_g,
        confidence_score = result.confidence_score,
        portion_estimate = result.portion_estimate,
        action           = result.action,
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /scan/recent
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/recent",
    response_model=list[RecentScanOut],
    summary="Return the 20 most recent unique foods the user has logged",
)
async def get_recent(
    current_user: CurrentUser,
    db:           DBSession,
) -> list[RecentScanOut]:
    # Fetch last 100 meals and deduplicate by food_name (keep most recent)
    result = await db.execute(
        select(Meal)
        .where(Meal.user_id == current_user.id)
        .order_by(desc(Meal.logged_at))
        .limit(100)
    )
    meals = result.scalars().all()

    seen: set[str] = set()
    items: list[RecentScanOut] = []
    for meal in meals:
        key = meal.food_name.lower().strip()
        if key in seen:
            continue
        seen.add(key)
        items.append(
            RecentScanOut(
                food_name = meal.food_name,
                calories  = float(meal.calories)  if meal.calories  else None,
                protein_g = float(meal.protein_g) if meal.protein_g else None,
                carbs_g   = float(meal.carbs_g)   if meal.carbs_g   else None,
                fat_g     = float(meal.fat_g)     if meal.fat_g     else None,
                photo_url = meal.photo_url,
            )
        )
        if len(items) >= 20:
            break

    return items
