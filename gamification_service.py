"""
backend/routers/profile.py — User profile & TDEE calculator.
"""
from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from backend.deps import CurrentUser, DBSession
from backend.models import User
from backend.schemas import ProfileUpdate, TDEEOut, TDEERequest, UserOut

router = APIRouter()


@router.get("", response_model=UserOut)
async def get_profile(current_user: CurrentUser) -> User:
    """Return current user profile."""
    return current_user


@router.put("", response_model=UserOut)
async def update_profile(
    data: ProfileUpdate,
    current_user: CurrentUser,
    db: DBSession,
) -> User:
    """Update profile fields."""
    if data.display_name is not None:
        current_user.display_name = data.display_name
    if data.timezone is not None:
        current_user.timezone = data.timezone
    if data.calorie_goal is not None:
        current_user.calorie_goal = data.calorie_goal
    if data.protein_goal is not None:
        current_user.protein_goal = data.protein_goal
    if data.carbs_goal is not None:
        current_user.carbs_goal = data.carbs_goal
    if data.fat_goal is not None:
        current_user.fat_goal = data.fat_goal
    await db.commit()
    return current_user


@router.post("/tdee", response_model=TDEEOut)
async def calculate_tdee(data: TDEERequest) -> TDEEOut:
    """Calculate BMR, TDEE and macro recommendations."""
    if data.sex == "male":
        bmr = 10 * data.weight_kg + 6.25 * data.height_cm - 5 * data.age + 5
    else:
        bmr = 10 * data.weight_kg + 6.25 * data.height_cm - 5 * data.age - 161

    multipliers = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9,
    }
    tdee = round(bmr * multipliers[data.activity])

    goal_adjustments = {
        "lose": -500,
        "maintain": 0,
        "gain": 300,
    }
    recommended_cal = tdee + goal_adjustments[data.goal]

    # Macros: 30% protein, 40% carbs, 30% fat
    protein_g = round(recommended_cal * 0.30 / 4)
    carbs_g = round(recommended_cal * 0.40 / 4)
    fat_g = round(recommended_cal * 0.30 / 9)

    return TDEEOut(
        bmr=round(bmr),
        tdee=tdee,
        recommended_cal=recommended_cal,
        protein_g=protein_g,
        carbs_g=carbs_g,
        fat_g=fat_g,
    )
