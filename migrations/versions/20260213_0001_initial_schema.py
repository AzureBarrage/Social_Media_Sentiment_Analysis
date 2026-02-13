"""initial schema

Revision ID: 20260213_0001
Revises:
Create Date: 2026-02-13 00:00:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260213_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=False)

    op.create_table(
        "posts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.Column("query", sa.String(length=255), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("sentiment_score", sa.Float(), nullable=False),
        sa.Column("sentiment_label", sa.String(length=8), nullable=False),
        sa.Column("analyzed_at", sa.DateTime(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("text_tsv", sa.Text(), nullable=True),
        sa.CheckConstraint("sentiment_label IN ('pos', 'neu', 'neg')", name="ck_posts_sentiment_label"),
        sa.UniqueConstraint("query", "text_hash", name="uq_posts_query_text_hash"),
    )
    op.create_index("ix_posts_created_at", "posts", ["created_at"], unique=False)
    op.create_index("ix_posts_query_created_at", "posts", ["query", "created_at"], unique=False)
    op.create_index(
        "ix_posts_sentiment_label_created_at",
        "posts",
        ["sentiment_label", "created_at"],
        unique=False,
    )

    op.create_table(
        "search_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("user_scope", sa.String(length=64), nullable=False),
        sa.Column("query", sa.String(length=255), nullable=False),
        sa.Column("time_range", sa.String(length=64), nullable=False),
        sa.Column("custom_start", sa.DateTime(), nullable=True),
        sa.Column("custom_end", sa.DateTime(), nullable=True),
        sa.Column("include_keywords", sa.Text(), nullable=False),
        sa.Column("exclude_keywords", sa.Text(), nullable=False),
        sa.Column("sentiment_filter", sa.String(length=8), nullable=True),
        sa.Column("max_items", sa.Integer(), nullable=False),
        sa.Column("params_hash", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_refreshed_at", sa.DateTime(), nullable=True),
        sa.Column("last_updated_at", sa.DateTime(), nullable=True),
        sa.Column("total_count", sa.Integer(), nullable=False),
        sa.Column("avg_sentiment", sa.Float(), nullable=False),
        sa.Column("pos_count", sa.Integer(), nullable=False),
        sa.Column("neu_count", sa.Integer(), nullable=False),
        sa.Column("neg_count", sa.Integer(), nullable=False),
        sa.Column("distribution_series", sa.JSON(), nullable=True),
        sa.Column("trend_series", sa.JSON(), nullable=True),
        sa.Column("volume_series", sa.JSON(), nullable=True),
        sa.Column("sample_positive", sa.JSON(), nullable=True),
        sa.Column("sample_negative", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.UniqueConstraint("params_hash", name="uq_search_runs_params_hash"),
    )
    op.create_index("ix_search_runs_user_id", "search_runs", ["user_id"], unique=False)
    op.create_index("ix_search_runs_user_scope", "search_runs", ["user_scope"], unique=False)
    op.create_index(
        "ix_search_runs_user_scope_created_at",
        "search_runs",
        ["user_scope", "created_at"],
        unique=False,
    )

    op.create_table(
        "saved_queries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("query", sa.String(length=255), nullable=False),
        sa.Column("default_time_range", sa.String(length=64), nullable=False),
        sa.Column("include_keywords", sa.Text(), nullable=False),
        sa.Column("exclude_keywords", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index("ix_saved_queries_user_id", "saved_queries", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_saved_queries_user_id", table_name="saved_queries")
    op.drop_table("saved_queries")

    op.drop_index("ix_search_runs_user_scope_created_at", table_name="search_runs")
    op.drop_index("ix_search_runs_user_scope", table_name="search_runs")
    op.drop_index("ix_search_runs_user_id", table_name="search_runs")
    op.drop_table("search_runs")

    op.drop_index("ix_posts_sentiment_label_created_at", table_name="posts")
    op.drop_index("ix_posts_query_created_at", table_name="posts")
    op.drop_index("ix_posts_created_at", table_name="posts")
    op.drop_table("posts")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

