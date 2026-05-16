"""
backend/routers/gamification.py — Gamification endpoints (stats, achievements, leaderboard, challenges).
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter
from sqlalchemy import desc, select

from backend.deps import CurrentUser, DBSession
from backend.models import Achievement, Challenge, Leaderboard, UserAchievement, UserChallenge, UserStats
from backend.schemas import (
    AchievementOut,
    ChallengeOut,
    ClaimOut,
    LeaderboardEntry,
    LeaderboardOut,
    UserStatsOut,
)
from backend.services.gamification_service import xp_to_next_level

router = APIRouter()


@router.get("/stats", response_model=UserStatsOut)
async def get_stats(current_user: CurrentUser, db: DBSession) -> UserStatsOut:
    """Return user gamification stats."""
    result = await db.execute(
        select(UserStats).where(UserStats.user_id == current_user.id)
    )
    stats = result.scalar_one_or_none()
    if stats is None:
        return UserStatsOut(
            total_xp=0,
            current_level=1,
            current_streak=0,
            longest_streak=0,
            total_meals_logged=0,
            xp_to_next_level=100,
        )
    return UserStatsOut(
        total_xp=stats.total_xp,
        current_level=stats.current_level,
        current_streak=stats.current_streak,
        longest_streak=stats.longest_streak,
        total_meals_logged=stats.total_meals_logged,
        xp_to_next_level=xp_to_next_level(stats.total_xp, stats.current_level),
    )


@router.get("/achievements", response_model=list[AchievementOut])
async def get_achievements(current_user: CurrentUser, db: DBSession) -> list[AchievementOut]:
    """Return all achievements with earned status."""
    ach_result = await db.execute(
        select(Achievement).where(Achievement.is_active == True).order_by(Achievement.sort_order)
    )
    achievements = ach_result.scalars().all()

    ua_result = await db.execute(
        select(UserAchievement).where(UserAchievement.user_id == current_user.id)
    )
    user_achievements = {ua.achievement_id: ua for ua in ua_result.scalars().all()}

    out: list[AchievementOut] = []
    for ach in achievements:
        ua = user_achievements.get(ach.id)
        out.append(
            AchievementOut(
                id=ach.id,
                code=ach.code,
                title=ach.title,
                description=ach.description,
                icon_url=ach.icon_url,
                xp_reward=ach.xp_reward,
                earned=ua is not None,
                earned_at=ua.earned_at if ua else None,
                notified=ua.notified if ua else False,
            )
        )
    return out


@router.get("/leaderboard", response_model=LeaderboardOut)
async def get_leaderboard(current_user: CurrentUser, db: DBSession) -> LeaderboardOut:
    """Return weekly leaderboard."""
    today = date.today()
    iso = today.isocalendar()
    period_key = f"{iso.year}-W{iso.week:02d}"

    result = await db.execute(
        select(Leaderboard)
        .where(
            Leaderboard.period == "weekly",
            Leaderboard.period_key == period_key,
        )
        .order_by(desc(Leaderboard.xp_earned))
        .limit(50)
    )
    rows = result.scalars().all()

    entries: list[LeaderboardEntry] = []
    my_rank = None
    for rank, lb in enumerate(rows, start=1):
        if lb.user_id == current_user.id:
            my_rank = rank
        entries.append(
            LeaderboardEntry(
                rank=rank,
                user_id=lb.user_id,
                display_name=None,  # populated via join in full version
                telegram_username=None,
                telegram_photo=None,
                xp_earned=lb.xp_earned,
                meals_logged=lb.meals_logged,
                streak=lb.streak,
                is_me=lb.user_id == current_user.id,
            )
        )

    return LeaderboardOut(
        period="weekly",
        period_key=period_key,
        entries=entries,
        my_rank=my_rank,
    )


@router.get("/challenges", response_model=list[ChallengeOut])
async def get_challenges(current_user: CurrentUser, db: DBSession) -> list[ChallengeOut]:
    """Return today's active challenges."""
    today = date.today()
    result = await db.execute(
        select(UserChallenge, Challenge)
        .join(Challenge, UserChallenge.challenge_id == Challenge.id)
        .where(
            UserChallenge.user_id == current_user.id,
            UserChallenge.challenge_date == today,
        )
    )

    out: list[ChallengeOut] = []
    for uc, ch in result.all():
        target = float(ch.target_value) if ch.target_value else 1.0
        progress = float(uc.progress) if uc.progress else 0.0
        pct = min(100.0, round(progress / target * 100, 1)) if target > 0 else 0.0
        out.append(
            ChallengeOut(
                id=ch.id,
                code=ch.code,
                title=ch.title,
                description=ch.description,
                challenge_type=ch.challenge_type.value,
                target_value=ch.target_value,
                target_unit=ch.target_unit,
                xp_reward=ch.xp_reward,
                progress=uc.progress,
                status=uc.status.value,
                pct_complete=pct,
            )
        )
    return out


@router.post("/claim", response_model=ClaimOut)
async def claim_reward(
    current_user: CurrentUser,
    db: DBSession,
) -> ClaimOut:
    """Placeholder for manual claim (achievements auto-award on meal log)."""
    return ClaimOut(xp_awarded=0, new_total_xp=0, new_level=1, level_up=False)
