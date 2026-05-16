"""
backend/schemas.py — Pydantic v2 schemas for NutriOS.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ─────────────────────────────────────────────────────────────────────────────
# Shared config
# ─────────────────────────────────────────────────────────────────────────────

class _ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ─────────────────────────────────────────────────────────────────────────────
# Auth
# ─────────────────────────────────────────────────────────────────────────────

class TelegramAuthRequest(BaseModel):
    init_data: str


class TokenOut(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    user:         "UserOut"


# ─────────────────────────────────────────────────────────────────────────────
# User
# ─────────────────────────────────────────────────────────────────────────────

class UserOut(_ORM):
    id:                int
    telegram_id:       int
    telegram_username: Optional[str]  = None
    telegram_first:    Optional[str]  = None
    telegram_last:     Optional[str]  = None
    telegram_photo:    Optional[str]  = None
    display_name:      Optional[str]  = None
    timezone:          str            = "UTC"
    calorie_goal:      Optional[int]  = None
    protein_goal:      Optional[int]  = None
    carbs_goal:        Optional[int]  = None
    fat_goal:          Optional[int]  = None
    created_at:        datetime


class ProfileUpdate(BaseModel):
    display_name:  Optional[str]  = None
    timezone:      Optional[str]  = None
    calorie_goal:  Optional[int]  = Field(None, ge=500, le=10_000)
    protein_goal:  Optional[int]  = Field(None, ge=0,   le=500)
    carbs_goal:    Optional[int]  = Field(None, ge=0,   le=1_000)
    fat_goal:      Optional[int]  = Field(None, ge=0,   le=500)


# ─────────────────────────────────────────────────────────────────────────────
# TDEE
# ─────────────────────────────────────────────────────────────────────────────

class TDEERequest(BaseModel):
    weight_kg: float = Field(..., gt=20,  le=300)
    height_cm: float = Field(..., gt=100, le=250)
    age:       int   = Field(..., gt=10,  le=100)
    sex:       str   = Field(..., pattern="^(male|female)$")
    activity:  str   = Field(..., pattern="^(sedentary|light|moderate|active|very_active)$")
    goal:      str   = Field(..., pattern="^(lose|maintain|gain)$")


class TDEEOut(BaseModel):
    bmr:             int
    tdee:            int
    recommended_cal: int
    protein_g:       int
    carbs_g:         int
    fat_g:           int


# ─────────────────────────────────────────────────────────────────────────────
# Meal
# ─────────────────────────────────────────────────────────────────────────────

class MealCreate(BaseModel):
    food_name:        str
    description:      Optional[str]     = None
    meal_type:        str               = "snack"
    serving_g:        Optional[Decimal] = None
    calories:         Optional[Decimal] = None
    protein_g:        Optional[Decimal] = None
    carbs_g:          Optional[Decimal] = None
    fat_g:            Optional[Decimal] = None
    fiber_g:          Optional[Decimal] = None
    sugar_g:          Optional[Decimal] = None
    photo_url:        Optional[str]     = None
    confidence_score: Optional[Decimal] = None
    logged_at:        Optional[datetime]= None


class MealUpdate(BaseModel):
    food_name:   Optional[str]     = None
    description: Optional[str]     = None
    meal_type:   Optional[str]     = None
    serving_g:   Optional[Decimal] = None
    calories:    Optional[Decimal] = None
    protein_g:   Optional[Decimal] = None
    carbs_g:     Optional[Decimal] = None
    fat_g:       Optional[Decimal] = None
    fiber_g:     Optional[Decimal] = None
    sugar_g:     Optional[Decimal] = None
    photo_url:   Optional[str]     = None
    logged_at:   Optional[datetime]= None


class MealOut(_ORM):
    id:               int
    user_id:          int
    food_name:        str
    description:      Optional[str]     = None
    meal_type:        str
    serving_g:        Optional[Decimal] = None
    calories:         Optional[Decimal] = None
    protein_g:        Optional[Decimal] = None
    carbs_g:          Optional[Decimal] = None
    fat_g:            Optional[Decimal] = None
    fiber_g:          Optional[Decimal] = None
    sugar_g:          Optional[Decimal] = None
    photo_url:        Optional[str]     = None
    confidence_score: Optional[Decimal] = None
    logged_at:        datetime
    created_at:       datetime


# ─────────────────────────────────────────────────────────────────────────────
# DailyLog
# ─────────────────────────────────────────────────────────────────────────────

class DailyLogOut(_ORM):
    id:                  int
    user_id:             int
    log_date:            date
    meal_count:          int
    total_calories:      Decimal
    total_protein_g:     Decimal
    total_carbs_g:       Decimal
    total_fat_g:         Decimal
    calorie_goal_met:    bool
    protein_goal_met:    bool
    carbs_goal_met:      bool
    fat_goal_met:        bool
    is_perfect_macro_day:bool


class TodayOut(BaseModel):
    meals:     list[MealOut]
    daily_log: Optional[DailyLogOut] = None


class MealHistoryOut(BaseModel):
    days: list[DailyLogOut]


# ─────────────────────────────────────────────────────────────────────────────
# Scan
# ─────────────────────────────────────────────────────────────────────────────

class ScanResult(BaseModel):
    food_name:        str
    calories:         Optional[float]   = None
    protein_g:        Optional[float]   = None
    carbs_g:          Optional[float]   = None
    fat_g:            Optional[float]   = None
    fiber_g:          Optional[float]   = None
    serving_g:        Optional[float]   = None
    confidence_score: Optional[float]   = None
    portion_estimate: Optional[str]     = None
    action:           str               = "log"  # "log" | "clarify" | "manual"


class RecentScanOut(BaseModel):
    food_name:  str
    calories:   Optional[float] = None
    protein_g:  Optional[float] = None
    carbs_g:    Optional[float] = None
    fat_g:      Optional[float] = None
    photo_url:  Optional[str]   = None


# ─────────────────────────────────────────────────────────────────────────────
# Gamification — stats
# ─────────────────────────────────────────────────────────────────────────────

class UserStatsOut(BaseModel):
    total_xp:           int
    current_level:      int
    current_streak:     int
    longest_streak:     int
    total_meals_logged: int
    xp_to_next_level:   int


# ─────────────────────────────────────────────────────────────────────────────
# Gamification — achievements
# ─────────────────────────────────────────────────────────────────────────────

class AchievementOut(BaseModel):
    id:          int
    code:        str
    title:       str
    description: str
    icon_url:    Optional[str]      = None
    xp_reward:   int
    earned:      bool               = False
    earned_at:   Optional[datetime] = None
    notified:    bool               = False


# ─────────────────────────────────────────────────────────────────────────────
# Gamification — leaderboard
# ─────────────────────────────────────────────────────────────────────────────

class LeaderboardEntry(BaseModel):
    rank:              int
    user_id:           int
    display_name:      Optional[str] = None
    telegram_username: Optional[str] = None
    telegram_photo:    Optional[str] = None
    xp_earned:         int
    meals_logged:      int
    streak:            int
    is_me:             bool          = False


class LeaderboardOut(BaseModel):
    period:     str
    period_key: str
    entries:    list[LeaderboardEntry]
    my_rank:    Optional[int] = None


# ─────────────────────────────────────────────────────────────────────────────
# Gamification — challenges
# ─────────────────────────────────────────────────────────────────────────────

class ChallengeOut(BaseModel):
    id:             int
    code:           str
    title:          str
    description:    str
    challenge_type: str
    target_value:   Optional[Decimal] = None
    target_unit:    Optional[str]     = None
    xp_reward:      int
    progress:       Decimal           = Decimal(0)
    status:         str               = "active"
    pct_complete:   float             = 0.0


# ─────────────────────────────────────────────────────────────────────────────
# Gamification — claim
# ─────────────────────────────────────────────────────────────────────────────

class ClaimRequest(BaseModel):
    achievement_id: int


class ClaimOut(BaseModel):
    xp_awarded:   int
    new_total_xp: int
    new_level:    int
    level_up:     bool
