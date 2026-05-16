"""
backend/routers/meals.py — Meal logging endpoints.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import desc, func, select

from backend.deps import CurrentUser, DBSession
from backend.models import DailyLog, Meal
from backend.schemas import MealCreate, MealOut, TodayOut
from backend.services.gamification_service import gamification_service

router = APIRouter()


@router.post("", response_model=MealOut, status_code=status.HTTP_201_CREATED)
async def create_meal(
    data: MealCreate,
    current_user: CurrentUser,
    db: DBSession,
) -> Meal:
    """Log a new meal and update daily aggregates."""
    meal = Meal(
        user_id=current_user.id,
        food_name=data.food_name,
        description=data.description,
        meal_type=data.meal_type or "snack",
        serving_g=data.serving_g,
        calories=data.calories or Decimal(0),
        protein_g=data.protein_g or Decimal(0),
        carbs_g=data.carbs_g or Decimal(0),
        fat_g=data.fat_g or Decimal(0),
        fiber_g=data.fiber_g,
        sugar_g=data.sugar_g,
        photo_url=data.photo_url,
        confidence_score=data.confidence_score,
        logged_at=data.logged_at or datetime.now(timezone.utc),
    )
    db.add(meal)
    await db.flush()

    # Upsert daily log
    today = date.today()
    result = await db.execute(
        select(DailyLog).where(
            DailyLog.user_id == current_user.id,
            DailyLog.log_date == today,
        )
    )
    daily = result.scalar_one_or_none()
    if daily is None:
        daily = DailyLog(
            user_id=current_user.id,
            log_date=today,
            meal_count=0,
            total_calories=Decimal(0),
            total_protein_g=Decimal(0),
            total_carbs_g=Decimal(0),
            total_fat_g=Decimal(0),
        )
        db.add(daily)

    daily.meal_count += 1
    daily.total_calories  += meal.calories  or Decimal(0)
    daily.total_protein_g += meal.protein_g or Decimal(0)
    daily.total_carbs_g   += meal.carbs_g   or Decimal(0)
    daily.total_fat_g     += meal.fat_g     or Decimal(0)

    # Goal checks
    if current_user.calorie_goal and daily.total_calories >= Decimal(current_user.calorie_goal):
        daily.calorie_goal_met = True
    if current_user.protein_goal and daily.total_protein_g >= Decimal(current_user.protein_goal):
        daily.protein_goal_met = True
    if current_user.carbs_goal and daily.total_carbs_g >= Decimal(current_user.carbs_goal):
        daily.carbs_goal_met = True
    if current_user.fat_goal and daily.total_fat_g >= Decimal(current_user.fat_goal):
        daily.fat_goal_met = True

    daily.is_perfect_macro_day = (
        daily.calorie_goal_met and daily.protein_goal_met and
        daily.carbs_goal_met and daily.fat_goal_met
    )

    await db.flush()
    await gamification_service.process_meal_logged(db, current_user, meal, daily)
    await db.commit()
    return meal


@router.get("/today", response_model=TodayOut)
async def get_today(
    current_user: CurrentUser,
    db: DBSession,
) -> TodayOut:
    """Return today's meals and daily aggregate."""
    today = date.today()

    meals_result = await db.execute(
        select(Meal)
        .where(
            Meal.user_id == current_user.id,
            func.date(Meal.logged_at) == today,
        )
        .order_by(desc(Meal.logged_at))
    )
    meals = meals_result.scalars().all()

    log_result = await db.execute(
        select(DailyLog).where(
            DailyLog.user_id == current_user.id,
            DailyLog.log_date == today,
        )
    )
    daily_log = log_result.scalar_one_or_none()

    return TodayOut(meals=meals, daily_log=daily_log)


@router.get("/history", response_model=list[MealOut])
async def get_history(
    current_user: CurrentUser,
    db: DBSession,
    days: int = 7,
) -> list[Meal]:
    """Return recent meals (default last 7 days)."""
    from datetime import timedelta
    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(Meal)
        .where(Meal.user_id == current_user.id, Meal.logged_at >= since)
        .order_by(desc(Meal.logged_at))
    )
    return result.scalars().all()


@router.delete("/{meal_id}")
async def delete_meal(
    meal_id: int,
    current_user: CurrentUser,
    db: DBSession,
) -> dict[str, bool]:
    """Delete a meal by ID."""
    result = await db.execute(
        select(Meal).where(Meal.id == meal_id, Meal.user_id == current_user.id)
    )
    meal = result.scalar_one_or_none()
    if meal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meal not found")

    await db.delete(meal)
    await db.commit()
    return {"ok": True}
