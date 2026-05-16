"""
backend/services/gamification_service.py — XP engine, level-ups, streaks,
achievement checks, challenge progress, and leaderboard updates.

Public interface
----------------
  gamification_service.process_meal_logged(db, user, meal, daily_log)
  gamification_service.award_xp(db, user, event, amount=None)  → XPResult
  xp_to_next_level(total_xp, current_level)                    → int
"""
from __future__ import annotations

import enum
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import (
    Achievement,
    Challenge,
    ChallengeStatus,
    ChallengeType,
    DailyLog,
    Leaderboard,
    Meal,
    User,
    UserAchievement,
    UserChallenge,
    UserStats,
    LEVEL_THRESHOLDS,
    MAX_LEVEL,
)

log = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# XP event catalogue
# ─────────────────────────────────────────────────────────────────────────────

class XPEvent(str, enum.Enum):
    MEAL_LOGGED         = "meal_logged"
    STREAK_EXTENDED     = "streak_extended"
    CHALLENGE_COMPLETED = "challenge_completed"
    ACHIEVEMENT_EARNED  = "achievement_earned"
    PERFECT_MACRO_DAY   = "perfect_macro_day"
    FIRST_MEAL_OF_DAY   = "first_meal_of_day"


_XP_DEFAULTS: dict[XPEvent, int] = {
    XPEvent.MEAL_LOGGED:         10,
    XPEvent.STREAK_EXTENDED:     15,
    XPEvent.CHALLENGE_COMPLETED: 25,
    XPEvent.ACHIEVEMENT_EARNED:  50,
    XPEvent.PERFECT_MACRO_DAY:   40,
    XPEvent.FIRST_MEAL_OF_DAY:   5,
}


# ─────────────────────────────────────────────────────────────────────────────
# Return types
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class XPResult:
    xp_earned:        int
    total_xp:         int
    previous_level:   int
    current_level:    int
    leveled_up:       bool
    new_achievements: list[str] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────────────
# Level helpers
# ─────────────────────────────────────────────────────────────────────────────

def _level_for_xp(total_xp: int) -> int:
    """Return the level a user should be at for the given total XP."""
    lvl = 1
    for level, threshold in sorted(LEVEL_THRESHOLDS.items()):
        if total_xp >= threshold:
            lvl = level
        else:
            break
    return min(lvl, MAX_LEVEL)


def xp_to_next_level(total_xp: int, current_level: int) -> int:
    """Return XP remaining to reach the next level (0 if already at max)."""
    next_lvl = current_level + 1
    if next_lvl not in LEVEL_THRESHOLDS:
        return 0
    return max(0, LEVEL_THRESHOLDS[next_lvl] - total_xp)


# ─────────────────────────────────────────────────────────────────────────────
# Main service
# ─────────────────────────────────────────────────────────────────────────────

class GamificationService:

    # ── Core XP award ────────────────────────────────────────────────────────

    async def award_xp(
        self,
        db:     AsyncSession,
        user:   User,
        event:  XPEvent,
        amount: int | None = None,
    ) -> XPResult:
        """
        Award XP to a user for an event and handle level-ups.
        Returns an XPResult describing the outcome.
        """
        stats = await self._get_or_create_stats(db, user)

        xp_earned     = amount if amount is not None else _XP_DEFAULTS.get(event, 0)
        previous_level = stats.current_level
        stats.total_xp += xp_earned

        new_level  = _level_for_xp(stats.total_xp)
        leveled_up = new_level > previous_level
        if leveled_up:
            stats.current_level = new_level

        return XPResult(
            xp_earned      = xp_earned,
            total_xp       = stats.total_xp,
            previous_level = previous_level,
            current_level  = stats.current_level,
            leveled_up     = leveled_up,
        )

    # ── Process a logged meal ─────────────────────────────────────────────────

    async def process_meal_logged(
        self,
        db:    AsyncSession,
        user:  User,
        meal:  Meal,
        log_entry: DailyLog,
    ) -> None:
        """
        Called after every successful meal log.  Handles:
        - XP for logging the meal
        - First-meal-of-day bonus
        - Streak updates
        - Challenge progress
        - Achievement checks
        - Leaderboard update
        """
        stats = await self._get_or_create_stats(db, user)
        today = datetime.now(timezone.utc).date()

        # ── First meal of the day bonus ──────────────────────────────────────
        if log_entry.meal_count == 1:
            await self.award_xp(db, user, XPEvent.FIRST_MEAL_OF_DAY)

        # ── Regular meal XP ──────────────────────────────────────────────────
        await self.award_xp(db, user, XPEvent.MEAL_LOGGED)

        # ── Streak update ────────────────────────────────────────────────────
        await self._update_streak(db, user, stats, today)

        # ── Perfect macro day ────────────────────────────────────────────────
        if log_entry.is_perfect_macro_day:
            await self.award_xp(db, user, XPEvent.PERFECT_MACRO_DAY)

        # ── Challenge progress ────────────────────────────────────────────────
        await self._update_challenges(db, user, meal, log_entry, today)

        # ── Achievement checks ────────────────────────────────────────────────
        await self._check_achievements(db, user, stats)

        # ── Stats counter ────────────────────────────────────────────────────
        stats.total_meals_logged += 1

        # ── Leaderboard ──────────────────────────────────────────────────────
        await self._update_leaderboard(db, user, stats, today)

    # ── Streak ───────────────────────────────────────────────────────────────

    async def _update_streak(
        self,
        db:    AsyncSession,
        user:  User,
        stats: UserStats,
        today: date,
    ) -> None:
        last = stats.last_log_date

        if last is None:
            # First ever log
            stats.current_streak = 1
            stats.last_log_date  = today
        elif last == today:
            pass   # already counted today
        elif last == today - timedelta(days=1):
            # Consecutive day
            stats.current_streak += 1
            stats.last_log_date   = today
            if stats.current_streak > stats.longest_streak:
                stats.longest_streak = stats.current_streak
            await self.award_xp(db, user, XPEvent.STREAK_EXTENDED)
        else:
            # Streak broken
            stats.current_streak = 1
            stats.last_log_date  = today

    # ── Challenge progress ────────────────────────────────────────────────────

    async def _update_challenges(
        self,
        db:        AsyncSession,
        user:      User,
        meal:      Meal,
        log_entry: DailyLog,
        today:     date,
    ) -> None:
        # Fetch today's active UserChallenge records
        uc_result = await db.execute(
            select(UserChallenge)
            .join(Challenge, UserChallenge.challenge_id == Challenge.id)
            .where(
                UserChallenge.user_id        == user.id,
                UserChallenge.challenge_date == today,
                UserChallenge.status         == ChallengeStatus.active,
            )
        )
        user_challenges = uc_result.scalars().all()

        for uc in user_challenges:
            ch_result = await db.execute(
                select(Challenge).where(Challenge.id == uc.challenge_id)
            )
            ch = ch_result.scalar_one_or_none()
            if ch is None:
                continue

            # Determine new progress based on challenge type
            if ch.challenge_type == ChallengeType.meal_count:
                uc.progress = Decimal(log_entry.meal_count)
            elif ch.challenge_type == ChallengeType.protein_goal:
                uc.progress = log_entry.total_protein_g
            elif ch.challenge_type == ChallengeType.calorie_limit:
                uc.progress = log_entry.total_calories
            elif ch.challenge_type == ChallengeType.fiber_goal:
                uc.progress = log_entry.total_fat_g  # placeholder
            else:
                continue

            # Check completion
            target = ch.target_value or Decimal(1)
            if ch.challenge_type == ChallengeType.calorie_limit:
                completed = uc.progress <= target and log_entry.meal_count > 0
            else:
                completed = uc.progress >= target

            if completed and uc.status == ChallengeStatus.active:
                uc.status = ChallengeStatus.completed
                await self.award_xp(db, user, XPEvent.CHALLENGE_COMPLETED, amount=ch.xp_reward)

    # ── Achievement checks ────────────────────────────────────────────────────

    async def _check_achievements(
        self,
        db:    AsyncSession,
        user:  User,
        stats: UserStats,
    ) -> None:
        # Fetch all active achievements
        ach_result = await db.execute(
            select(Achievement).where(Achievement.is_active == True)
        )
        achievements = ach_result.scalars().all()

        # Fetch already-earned achievement IDs
        ua_result = await db.execute(
            select(UserAchievement.achievement_id)
            .where(UserAchievement.user_id == user.id)
        )
        earned_ids: set[int] = {row[0] for row in ua_result.all()}

        for ach in achievements:
            if ach.id in earned_ids:
                continue
            if self._qualifies(ach, stats):
                ua = UserAchievement(
                    user_id        = user.id,
                    achievement_id = ach.id,
                    notified       = False,
                )
                db.add(ua)
                log.info("Achievement unlocked: user=%d code=%s", user.id, ach.code)

    def _qualifies(self, ach: Achievement, stats: UserStats) -> bool:
        """Return True if the user's current stats satisfy the achievement."""
        code = ach.code
        if code == "first_meal":
            return stats.total_meals_logged >= 1
        if code == "streak_3":
            return stats.current_streak >= 3
        if code == "streak_7":
            return stats.current_streak >= 7
        if code == "streak_14":
            return stats.current_streak >= 14
        if code == "streak_30":
            return stats.current_streak >= 30
        if code == "meals_10":
            return stats.total_meals_logged >= 10
        if code == "meals_50":
            return stats.total_meals_logged >= 50
        if code == "meals_100":
            return stats.total_meals_logged >= 100
        if code == "level_5":
            return stats.current_level >= 5
        if code == "level_10":
            return stats.current_level >= 10
        if code == "xp_1000":
            return stats.total_xp >= 1_000
        if code == "xp_5000":
            return stats.total_xp >= 5_000
        # Unknown achievement codes are ignored
        return False

    # ── Leaderboard ───────────────────────────────────────────────────────────

    async def _update_leaderboard(
        self,
        db:    AsyncSession,
        user:  User,
        stats: UserStats,
        today: date,
    ) -> None:
        iso        = today.isocalendar()
        period_key = f"{iso.year}-W{iso.week:02d}"

        lb_result = await db.execute(
            select(Leaderboard).where(
                Leaderboard.user_id    == user.id,
                Leaderboard.period     == "weekly",
                Leaderboard.period_key == period_key,
            )
        )
        lb = lb_result.scalar_one_or_none()

        if lb is None:
            lb = Leaderboard(
                user_id    = user.id,
                period     = "weekly",
                period_key = period_key,
                xp_earned  = 0,
                meals_logged = 0,
                streak     = 0,
            )
            db.add(lb)

        lb.meals_logged += 1
        lb.xp_earned     = stats.total_xp  # snapshot total (weekly delta tracked separately if needed)
        lb.streak        = stats.current_streak

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _get_or_create_stats(self, db: AsyncSession, user: User) -> UserStats:
        result = await db.execute(
            select(UserStats).where(UserStats.user_id == user.id)
        )
        stats = result.scalar_one_or_none()
        if stats is None:
            stats = UserStats(user_id=user.id)
            db.add(stats)
            await db.flush()
        return stats


# ─────────────────────────────────────────────────────────────────────────────
# Singleton
# ─────────────────────────────────────────────────────────────────────────────

gamification_service = GamificationService()
