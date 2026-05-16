"""
backend/models.py — SQLAlchemy ORM models for NutriOS.

Tables
------
  users              — Telegram users + calorie/macro goals
  meals              — Individual food log entries
  daily_logs         — Aggregated daily totals per user
  user_stats         — XP, level, streak counters
  achievements       — Achievement catalogue
  user_achievements  — Which achievements each user has earned
  challenges         — Daily challenge catalogue
  user_challenges    — Per-user daily challenge instances
  leaderboards       — Weekly XP leaderboard snapshots
  friends            — Friend relationships
  meal_shares        — Meals shared between users
"""

from __future__ import annotations

import enum
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────

class MealType(str, enum.Enum):
    breakfast = "breakfast"
    lunch     = "lunch"
    dinner    = "dinner"
    snack     = "snack"


class ChallengeType(str, enum.Enum):
    protein_goal  = "protein_goal"
    calorie_limit = "calorie_limit"
    meal_count    = "meal_count"
    fiber_goal    = "fiber_goal"
    water_goal    = "water_goal"


class ChallengeStatus(str, enum.Enum):
    active    = "active"
    completed = "completed"
    failed    = "failed"


class FriendStatus(str, enum.Enum):
    pending  = "pending"
    accepted = "accepted"
    blocked  = "blocked"


# ─────────────────────────────────────────────────────────────────────────────
# Level thresholds  (total XP needed to reach each level)
# ─────────────────────────────────────────────────────────────────────────────

LEVEL_THRESHOLDS: dict[int, int] = {
    1:  0,
    2:  100,
    3:  250,
    4:  500,
    5:  900,
    6:  1_400,
    7:  2_100,
    8:  3_000,
    9:  4_200,
    10: 5_800,
    11: 7_700,
    12: 10_000,
    13: 12_800,
    14: 16_200,
    15: 20_200,
    16: 25_000,
    17: 30_700,
    18: 37_500,
    19: 45_500,
    20: 55_000,
}

MAX_LEVEL = max(LEVEL_THRESHOLDS)


# ─────────────────────────────────────────────────────────────────────────────
# User
# ─────────────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Telegram identity
    telegram_id:       Mapped[int]         = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    telegram_username: Mapped[str | None]  = mapped_column(String(255))
    telegram_first:    Mapped[str | None]  = mapped_column(String(255))
    telegram_last:     Mapped[str | None]  = mapped_column(String(255))
    telegram_photo:    Mapped[str | None]  = mapped_column(Text)   # CDN URL

    # Display / settings
    display_name:  Mapped[str | None]  = mapped_column(String(255))
    timezone:      Mapped[str]          = mapped_column(String(64), default="UTC", server_default="UTC")
    language_code: Mapped[str | None]  = mapped_column(String(8))

    # Calorie / macro goals
    calorie_goal: Mapped[int | None] = mapped_column(Integer)
    protein_goal: Mapped[int | None] = mapped_column(Integer)
    carbs_goal:   Mapped[int | None] = mapped_column(Integer)
    fat_goal:     Mapped[int | None] = mapped_column(Integer)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    # Relationships
    meals:            Mapped[list["Meal"]]            = relationship(back_populates="user", cascade="all, delete-orphan")
    daily_logs:       Mapped[list["DailyLog"]]        = relationship(back_populates="user", cascade="all, delete-orphan")
    stats:            Mapped["UserStats | None"]       = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    user_achievements:Mapped[list["UserAchievement"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    user_challenges:  Mapped[list["UserChallenge"]]   = relationship(back_populates="user", cascade="all, delete-orphan")


# ─────────────────────────────────────────────────────────────────────────────
# Meal
# ─────────────────────────────────────────────────────────────────────────────

class Meal(Base):
    __tablename__ = "meals"

    id:      Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # Food info
    food_name:   Mapped[str]       = mapped_column(String(512), nullable=False)
    description: Mapped[str | None]= mapped_column(Text)
    meal_type:   Mapped[str]        = mapped_column(String(32), default="snack")

    # Nutrition (nullable — may be added later)
    serving_g:        Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    calories:         Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    protein_g:        Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    carbs_g:          Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fat_g:            Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    fiber_g:          Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    sugar_g:          Mapped[Decimal | None] = mapped_column(Numeric(8, 2))

    # Scan metadata
    photo_url:        Mapped[str | None]     = mapped_column(Text)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))  # 0.0000–1.0000

    # Timestamps
    logged_at:  Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="meals")


# ─────────────────────────────────────────────────────────────────────────────
# DailyLog
# ─────────────────────────────────────────────────────────────────────────────

class DailyLog(Base):
    __tablename__ = "daily_logs"
    __table_args__ = (UniqueConstraint("user_id", "log_date", name="uq_daily_log_user_date"),)

    id:      Mapped[int]  = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int]  = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    log_date:Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Aggregated totals (recomputed on every meal mutation)
    meal_count:      Mapped[int]            = mapped_column(Integer,      default=0, server_default="0")
    total_calories:  Mapped[Decimal]        = mapped_column(Numeric(9,2), default=Decimal(0), server_default="0")
    total_protein_g: Mapped[Decimal]        = mapped_column(Numeric(9,2), default=Decimal(0), server_default="0")
    total_carbs_g:   Mapped[Decimal]        = mapped_column(Numeric(9,2), default=Decimal(0), server_default="0")
    total_fat_g:     Mapped[Decimal]        = mapped_column(Numeric(9,2), default=Decimal(0), server_default="0")

    # Goal attainment flags
    calorie_goal_met:    Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    protein_goal_met:    Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    carbs_goal_met:      Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    fat_goal_met:        Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_perfect_macro_day:Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    # Relationships
    user: Mapped["User"] = relationship(back_populates="daily_logs")


# ─────────────────────────────────────────────────────────────────────────────
# UserStats
# ─────────────────────────────────────────────────────────────────────────────

class UserStats(Base):
    __tablename__ = "user_stats"

    id:      Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    total_xp:          Mapped[int]        = mapped_column(Integer, default=0, server_default="0")
    current_level:     Mapped[int]        = mapped_column(Integer, default=1, server_default="1")
    current_streak:    Mapped[int]        = mapped_column(Integer, default=0, server_default="0")
    longest_streak:    Mapped[int]        = mapped_column(Integer, default=0, server_default="0")
    total_meals_logged:Mapped[int]        = mapped_column(Integer, default=0, server_default="0")
    last_log_date:     Mapped[date | None]= mapped_column(Date)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="stats")


# ─────────────────────────────────────────────────────────────────────────────
# Achievement catalogue
# ─────────────────────────────────────────────────────────────────────────────

class Achievement(Base):
    __tablename__ = "achievements"

    id:          Mapped[int]       = mapped_column(Integer, primary_key=True)
    code:        Mapped[str]       = mapped_column(String(64), unique=True, nullable=False)
    title:       Mapped[str]       = mapped_column(String(255), nullable=False)
    description: Mapped[str]       = mapped_column(Text, nullable=False)
    icon_url:    Mapped[str | None]= mapped_column(Text)
    xp_reward:   Mapped[int]       = mapped_column(Integer, default=50)
    is_active:   Mapped[bool]      = mapped_column(Boolean, default=True, server_default="true")
    sort_order:  Mapped[int]       = mapped_column(Integer, default=0, server_default="0")

    # Relationships
    user_achievements: Mapped[list["UserAchievement"]] = relationship(back_populates="achievement")


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    __table_args__ = (UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),)

    id:             Mapped[int]      = mapped_column(Integer, primary_key=True)
    user_id:        Mapped[int]      = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    achievement_id: Mapped[int]      = mapped_column(Integer, ForeignKey("achievements.id", ondelete="CASCADE"), nullable=False)
    earned_at:      Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    notified:       Mapped[bool]     = mapped_column(Boolean, default=False, server_default="false")

    # Relationships
    user:        Mapped["User"]        = relationship(back_populates="user_achievements")
    achievement: Mapped["Achievement"] = relationship(back_populates="user_achievements")


# ─────────────────────────────────────────────────────────────────────────────
# Challenge catalogue
# ─────────────────────────────────────────────────────────────────────────────

class Challenge(Base):
    __tablename__ = "challenges"

    id:             Mapped[int]          = mapped_column(Integer, primary_key=True)
    code:           Mapped[str]          = mapped_column(String(64), unique=True, nullable=False)
    title:          Mapped[str]          = mapped_column(String(255), nullable=False)
    description:    Mapped[str]          = mapped_column(Text, nullable=False)
    challenge_type: Mapped[ChallengeType]= mapped_column(Enum(ChallengeType), nullable=False)
    target_value:   Mapped[Decimal]      = mapped_column(Numeric(10, 2), nullable=False)
    target_unit:    Mapped[str]          = mapped_column(String(32), default="")
    xp_reward:      Mapped[int]          = mapped_column(Integer, default=25)
    is_active:      Mapped[bool]         = mapped_column(Boolean, default=True, server_default="true")
    is_daily:       Mapped[bool]         = mapped_column(Boolean, default=True, server_default="true")

    # Relationships
    user_challenges: Mapped[list["UserChallenge"]] = relationship(back_populates="challenge")


class UserChallenge(Base):
    __tablename__ = "user_challenges"
    __table_args__ = (UniqueConstraint("user_id", "challenge_id", "challenge_date", name="uq_user_challenge_date"),)

    id:             Mapped[int]             = mapped_column(Integer, primary_key=True)
    user_id:        Mapped[int]             = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    challenge_id:   Mapped[int]             = mapped_column(Integer, ForeignKey("challenges.id", ondelete="CASCADE"), nullable=False)
    challenge_date: Mapped[date]            = mapped_column(Date, nullable=False, index=True)
    status:         Mapped[ChallengeStatus] = mapped_column(Enum(ChallengeStatus), default=ChallengeStatus.active)
    progress:       Mapped[Decimal]         = mapped_column(Numeric(10, 2), default=Decimal(0), server_default="0")

    # Relationships
    user:      Mapped["User"]      = relationship(back_populates="user_challenges")
    challenge: Mapped["Challenge"] = relationship(back_populates="user_challenges")


# ─────────────────────────────────────────────────────────────────────────────
# Leaderboard
# ─────────────────────────────────────────────────────────────────────────────

class Leaderboard(Base):
    __tablename__ = "leaderboards"
    __table_args__ = (UniqueConstraint("user_id", "period", "period_key", name="uq_leaderboard_entry"),)

    id:          Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id:     Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    period:      Mapped[str] = mapped_column(String(16), nullable=False)   # "weekly"
    period_key:  Mapped[str] = mapped_column(String(16), nullable=False)   # "2024-W22"
    xp_earned:   Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    meals_logged:Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    streak:      Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    # Relationships
    user: Mapped["User"] = relationship()


# ─────────────────────────────────────────────────────────────────────────────
# Friend
# ─────────────────────────────────────────────────────────────────────────────

class Friend(Base):
    __tablename__ = "friends"
    __table_args__ = (UniqueConstraint("user_id", "friend_id", name="uq_friend_pair"),)

    id:        Mapped[int]          = mapped_column(Integer, primary_key=True)
    user_id:   Mapped[int]          = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    friend_id: Mapped[int]          = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status:    Mapped[FriendStatus] = mapped_column(Enum(FriendStatus), default=FriendStatus.pending)
    created_at:Mapped[datetime]     = mapped_column(DateTime(timezone=True), default=_now)

    user:   Mapped["User"] = relationship(foreign_keys=[user_id])
    friend: Mapped["User"] = relationship(foreign_keys=[friend_id])


# ─────────────────────────────────────────────────────────────────────────────
# MealShare
# ─────────────────────────────────────────────────────────────────────────────

class MealShare(Base):
    __tablename__ = "meal_shares"

    id:         Mapped[int]      = mapped_column(Integer, primary_key=True)
    meal_id:    Mapped[int]      = mapped_column(Integer, ForeignKey("meals.id", ondelete="CASCADE"), nullable=False)
    shared_by:  Mapped[int]      = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    shared_to:  Mapped[int | None]= mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    meal:        Mapped["Meal"] = relationship()
    sharer:      Mapped["User"] = relationship(foreign_keys=[shared_by])
    recipient:   Mapped["User | None"] = relationship(foreign_keys=[shared_to])
