"""0001_initial — create all NutriOS tables and seed achievement/challenge data.

Revision ID: 0001_initial
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# ── Identifiers ───────────────────────────────────────────────────────────────
revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


# ─────────────────────────────────────────────────────────────────────────────
# Upgrade
# ─────────────────────────────────────────────────────────────────────────────

def upgrade() -> None:

    # ── ENUM types ────────────────────────────────────────────────────────────
    challenge_type_enum  = sa.Enum("protein_goal","calorie_limit","meal_count","fiber_goal","water_goal",
                                   name="challengetype")
    challenge_status_enum= sa.Enum("active","completed","failed", name="challengestatus")
    friend_status_enum   = sa.Enum("pending","accepted","blocked",  name="friendstatus")

    challenge_type_enum.create(op.get_bind(), checkfirst=True)
    challenge_status_enum.create(op.get_bind(), checkfirst=True)
    friend_status_enum.create(op.get_bind(), checkfirst=True)

    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id",                sa.Integer(),     primary_key=True),
        sa.Column("telegram_id",       sa.BigInteger(),  nullable=False),
        sa.Column("telegram_username", sa.String(255)),
        sa.Column("telegram_first",    sa.String(255)),
        sa.Column("telegram_last",     sa.String(255)),
        sa.Column("telegram_photo",    sa.Text()),
        sa.Column("display_name",      sa.String(255)),
        sa.Column("timezone",          sa.String(64),    server_default="UTC", nullable=False),
        sa.Column("language_code",     sa.String(8)),
        sa.Column("calorie_goal",      sa.Integer()),
        sa.Column("protein_goal",      sa.Integer()),
        sa.Column("carbs_goal",        sa.Integer()),
        sa.Column("fat_goal",          sa.Integer()),
        sa.Column("created_at",        sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at",        sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_telegram_id", "users", ["telegram_id"], unique=True)

    # ── meals ─────────────────────────────────────────────────────────────────
    op.create_table(
        "meals",
        sa.Column("id",               sa.Integer(),          primary_key=True),
        sa.Column("user_id",          sa.Integer(),          sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("food_name",        sa.String(512),        nullable=False),
        sa.Column("description",      sa.Text()),
        sa.Column("meal_type",        sa.String(32),         server_default="snack"),
        sa.Column("serving_g",        sa.Numeric(8, 2)),
        sa.Column("calories",         sa.Numeric(8, 2)),
        sa.Column("protein_g",        sa.Numeric(8, 2)),
        sa.Column("carbs_g",          sa.Numeric(8, 2)),
        sa.Column("fat_g",            sa.Numeric(8, 2)),
        sa.Column("fiber_g",          sa.Numeric(8, 2)),
        sa.Column("sugar_g",          sa.Numeric(8, 2)),
        sa.Column("photo_url",        sa.Text()),
        sa.Column("confidence_score", sa.Numeric(5, 4)),
        sa.Column("logged_at",        sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at",       sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_meals_user_id",   "meals", ["user_id"])
    op.create_index("ix_meals_logged_at", "meals", ["logged_at"])

    # ── daily_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "daily_logs",
        sa.Column("id",                   sa.Integer(),          primary_key=True),
        sa.Column("user_id",              sa.Integer(),          sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("log_date",             sa.Date(),             nullable=False),
        sa.Column("meal_count",           sa.Integer(),          server_default="0"),
        sa.Column("total_calories",       sa.Numeric(9, 2),      server_default="0"),
        sa.Column("total_protein_g",      sa.Numeric(9, 2),      server_default="0"),
        sa.Column("total_carbs_g",        sa.Numeric(9, 2),      server_default="0"),
        sa.Column("total_fat_g",          sa.Numeric(9, 2),      server_default="0"),
        sa.Column("calorie_goal_met",     sa.Boolean(),          server_default="false"),
        sa.Column("protein_goal_met",     sa.Boolean(),          server_default="false"),
        sa.Column("carbs_goal_met",       sa.Boolean(),          server_default="false"),
        sa.Column("fat_goal_met",         sa.Boolean(),          server_default="false"),
        sa.Column("is_perfect_macro_day", sa.Boolean(),          server_default="false"),
        sa.UniqueConstraint("user_id", "log_date", name="uq_daily_log_user_date"),
    )
    op.create_index("ix_daily_logs_user_id",  "daily_logs", ["user_id"])
    op.create_index("ix_daily_logs_log_date", "daily_logs", ["log_date"])

    # ── user_stats ────────────────────────────────────────────────────────────
    op.create_table(
        "user_stats",
        sa.Column("id",                 sa.Integer(), primary_key=True),
        sa.Column("user_id",            sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("total_xp",           sa.Integer(), server_default="0"),
        sa.Column("current_level",      sa.Integer(), server_default="1"),
        sa.Column("current_streak",     sa.Integer(), server_default="0"),
        sa.Column("longest_streak",     sa.Integer(), server_default="0"),
        sa.Column("total_meals_logged", sa.Integer(), server_default="0"),
        sa.Column("last_log_date",      sa.Date()),
        sa.UniqueConstraint("user_id", name="uq_user_stats_user_id"),
    )
    op.create_index("ix_user_stats_user_id", "user_stats", ["user_id"])

    # ── achievements ──────────────────────────────────────────────────────────
    op.create_table(
        "achievements",
        sa.Column("id",          sa.Integer(),    primary_key=True),
        sa.Column("code",        sa.String(64),   nullable=False),
        sa.Column("title",       sa.String(255),  nullable=False),
        sa.Column("description", sa.Text(),       nullable=False),
        sa.Column("icon_url",    sa.Text()),
        sa.Column("xp_reward",   sa.Integer(),    server_default="50"),
        sa.Column("is_active",   sa.Boolean(),    server_default="true"),
        sa.Column("sort_order",  sa.Integer(),    server_default="0"),
        sa.UniqueConstraint("code", name="uq_achievements_code"),
    )

    # ── user_achievements ─────────────────────────────────────────────────────
    op.create_table(
        "user_achievements",
        sa.Column("id",             sa.Integer(),                sa.Sequence("user_achievements_id_seq"), primary_key=True),
        sa.Column("user_id",        sa.Integer(),                sa.ForeignKey("users.id",        ondelete="CASCADE"), nullable=False),
        sa.Column("achievement_id", sa.Integer(),                sa.ForeignKey("achievements.id", ondelete="CASCADE"), nullable=False),
        sa.Column("earned_at",      sa.DateTime(timezone=True),  server_default=sa.func.now()),
        sa.Column("notified",       sa.Boolean(),                server_default="false"),
        sa.UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),
    )
    op.create_index("ix_user_achievements_user_id", "user_achievements", ["user_id"])

    # ── challenges ────────────────────────────────────────────────────────────
    op.create_table(
        "challenges",
        sa.Column("id",             sa.Integer(),           primary_key=True),
        sa.Column("code",           sa.String(64),          nullable=False),
        sa.Column("title",          sa.String(255),         nullable=False),
        sa.Column("description",    sa.Text(),              nullable=False),
        sa.Column("challenge_type", challenge_type_enum,    nullable=False),
        sa.Column("target_value",   sa.Numeric(10, 2),      nullable=False),
        sa.Column("target_unit",    sa.String(32),          server_default=""),
        sa.Column("xp_reward",      sa.Integer(),           server_default="25"),
        sa.Column("is_active",      sa.Boolean(),           server_default="true"),
        sa.Column("is_daily",       sa.Boolean(),           server_default="true"),
        sa.UniqueConstraint("code", name="uq_challenges_code"),
    )

    # ── user_challenges ───────────────────────────────────────────────────────
    op.create_table(
        "user_challenges",
        sa.Column("id",             sa.Integer(),           primary_key=True),
        sa.Column("user_id",        sa.Integer(),           sa.ForeignKey("users.id",    ondelete="CASCADE"), nullable=False),
        sa.Column("challenge_id",   sa.Integer(),           sa.ForeignKey("challenges.id", ondelete="CASCADE"), nullable=False),
        sa.Column("challenge_date", sa.Date(),              nullable=False),
        sa.Column("status",         challenge_status_enum, server_default="active"),
        sa.Column("progress",       sa.Numeric(10, 2),      server_default="0"),
        sa.UniqueConstraint("user_id", "challenge_id", "challenge_date", name="uq_user_challenge_date"),
    )
    op.create_index("ix_user_challenges_user_id",        "user_challenges", ["user_id"])
    op.create_index("ix_user_challenges_challenge_date", "user_challenges", ["challenge_date"])

    # ── leaderboards ──────────────────────────────────────────────────────────
    op.create_table(
        "leaderboards",
        sa.Column("id",           sa.Integer(), primary_key=True),
        sa.Column("user_id",      sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period",       sa.String(16), nullable=False),
        sa.Column("period_key",   sa.String(16), nullable=False),
        sa.Column("xp_earned",    sa.Integer(), server_default="0"),
        sa.Column("meals_logged", sa.Integer(), server_default="0"),
        sa.Column("streak",       sa.Integer(), server_default="0"),
        sa.UniqueConstraint("user_id", "period", "period_key", name="uq_leaderboard_entry"),
    )
    op.create_index("ix_leaderboards_user_id",    "leaderboards", ["user_id"])
    op.create_index("ix_leaderboards_period_key", "leaderboards", ["period", "period_key"])

    # ── friends ───────────────────────────────────────────────────────────────
    op.create_table(
        "friends",
        sa.Column("id",         sa.Integer(), primary_key=True),
        sa.Column("user_id",    sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("friend_id",  sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status",     friend_status_enum, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "friend_id", name="uq_friend_pair"),
    )

    # ── meal_shares ───────────────────────────────────────────────────────────
    op.create_table(
        "meal_shares",
        sa.Column("id",         sa.Integer(), primary_key=True),
        sa.Column("meal_id",    sa.Integer(), sa.ForeignKey("meals.id",  ondelete="CASCADE"),  nullable=False),
        sa.Column("shared_by",  sa.Integer(), sa.ForeignKey("users.id",  ondelete="CASCADE"),  nullable=False),
        sa.Column("shared_to",  sa.Integer(), sa.ForeignKey("users.id",  ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── Seed: achievements ────────────────────────────────────────────────────
    op.bulk_insert(
        sa.table(
            "achievements",
            sa.column("code"),
            sa.column("title"),
            sa.column("description"),
            sa.column("xp_reward"),
            sa.column("sort_order"),
        ),
        [
            {"code":"first_meal",  "title":"First Bite",       "description":"Log your very first meal.",              "xp_reward":25,  "sort_order":1},
            {"code":"meals_10",    "title":"10 Meals",          "description":"Log 10 meals total.",                    "xp_reward":50,  "sort_order":2},
            {"code":"meals_50",    "title":"50 Meals",          "description":"Log 50 meals total.",                    "xp_reward":100, "sort_order":3},
            {"code":"meals_100",   "title":"Century Club",      "description":"Log 100 meals total.",                   "xp_reward":200, "sort_order":4},
            {"code":"streak_3",    "title":"3-Day Streak",      "description":"Log meals 3 days in a row.",             "xp_reward":30,  "sort_order":5},
            {"code":"streak_7",    "title":"Week Warrior",      "description":"Log meals 7 days in a row.",             "xp_reward":75,  "sort_order":6},
            {"code":"streak_14",   "title":"Fortnight Hero",    "description":"Log meals 14 days in a row.",            "xp_reward":150, "sort_order":7},
            {"code":"streak_30",   "title":"Iron Will",         "description":"Log meals 30 days in a row.",            "xp_reward":300, "sort_order":8},
            {"code":"level_5",     "title":"Level 5",           "description":"Reach Level 5.",                         "xp_reward":50,  "sort_order":9},
            {"code":"level_10",    "title":"Level 10",          "description":"Reach Level 10.",                        "xp_reward":100, "sort_order":10},
            {"code":"xp_1000",     "title":"1K XP",             "description":"Accumulate 1,000 total XP.",             "xp_reward":25,  "sort_order":11},
            {"code":"xp_5000",     "title":"5K XP",             "description":"Accumulate 5,000 total XP.",             "xp_reward":75,  "sort_order":12},
        ],
    )

    # ── Seed: daily challenges ────────────────────────────────────────────────
    op.bulk_insert(
        sa.table(
            "challenges",
            sa.column("code"),
            sa.column("title"),
            sa.column("description"),
            sa.column("challenge_type"),
            sa.column("target_value"),
            sa.column("target_unit"),
            sa.column("xp_reward"),
        ),
        [
            {
                "code":"daily_protein","title":"Protein Power",
                "description":"Hit your daily protein goal.",
                "challenge_type":"protein_goal","target_value":"100","target_unit":"g","xp_reward":25,
            },
            {
                "code":"daily_calories","title":"Stay On Track",
                "description":"Log at least 3 meals today.",
                "challenge_type":"meal_count","target_value":"3","target_unit":"meals","xp_reward":20,
            },
            {
                "code":"calorie_limit","title":"Calorie Champion",
                "description":"Stay within your calorie goal today.",
                "challenge_type":"calorie_limit","target_value":"2000","target_unit":"kcal","xp_reward":30,
            },
        ],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Downgrade
# ─────────────────────────────────────────────────────────────────────────────

def downgrade() -> None:
    op.drop_table("meal_shares")
    op.drop_table("friends")
    op.drop_table("leaderboards")
    op.drop_table("user_challenges")
    op.drop_table("challenges")
    op.drop_table("user_achievements")
    op.drop_table("achievements")
    op.drop_table("user_stats")
    op.drop_table("daily_logs")
    op.drop_table("meals")
    op.drop_table("users")

    for enum_name in ("challengetype", "challengestatus", "friendstatus"):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
