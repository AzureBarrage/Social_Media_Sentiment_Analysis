from __future__ import annotations

from datetime import UTC, datetime

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Index, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    search_runs = db.relationship("SearchRun", back_populates="user", lazy="dynamic")
    saved_queries = db.relationship("SavedQuery", back_populates="user", lazy="dynamic")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(64), nullable=False, default="dataset")
    external_id = db.Column(db.String(128), nullable=True)
    query = db.Column(db.String(255), nullable=False)
    text = db.Column(db.Text, nullable=False)
    text_hash = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    sentiment_score = db.Column(db.Float, nullable=False)
    sentiment_label = db.Column(db.String(8), nullable=False)
    analyzed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    language = db.Column(db.String(32), nullable=True)
    text_tsv = db.Column(Text().with_variant(TSVECTOR(), "postgresql"), nullable=True)

    __table_args__ = (
        UniqueConstraint("query", "text_hash", name="uq_posts_query_text_hash"),
        CheckConstraint("sentiment_label IN ('pos', 'neu', 'neg')", name="ck_posts_sentiment_label"),
        Index("ix_posts_query_created_at", "query", "created_at"),
        Index("ix_posts_sentiment_label_created_at", "sentiment_label", "created_at"),
    )


class SearchRun(db.Model):
    __tablename__ = "search_runs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    user_scope = db.Column(db.String(64), nullable=False, default="anon", index=True)
    query = db.Column(db.String(255), nullable=False)
    time_range = db.Column(db.String(64), nullable=False)
    custom_start = db.Column(db.DateTime, nullable=True)
    custom_end = db.Column(db.DateTime, nullable=True)
    include_keywords = db.Column(db.Text, nullable=False, default="")
    exclude_keywords = db.Column(db.Text, nullable=False, default="")
    sentiment_filter = db.Column(db.String(8), nullable=True)
    max_items = db.Column(db.Integer, nullable=False, default=200)
    params_hash = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_refreshed_at = db.Column(db.DateTime, nullable=True)
    last_updated_at = db.Column(db.DateTime, nullable=True)

    total_count = db.Column(db.Integer, nullable=False, default=0)
    avg_sentiment = db.Column(db.Float, nullable=False, default=0.0)
    pos_count = db.Column(db.Integer, nullable=False, default=0)
    neu_count = db.Column(db.Integer, nullable=False, default=0)
    neg_count = db.Column(db.Integer, nullable=False, default=0)

    distribution_series = db.Column(db.JSON, nullable=True)
    trend_series = db.Column(db.JSON, nullable=True)
    volume_series = db.Column(db.JSON, nullable=True)
    sample_positive = db.Column(db.JSON, nullable=True)
    sample_negative = db.Column(db.JSON, nullable=True)

    user = db.relationship("User", back_populates="search_runs")

    __table_args__ = (
        UniqueConstraint("params_hash", name="uq_search_runs_params_hash"),
        Index("ix_search_runs_user_scope_created_at", "user_scope", "created_at"),
    )


class SavedQuery(db.Model):
    __tablename__ = "saved_queries"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    query = db.Column(db.String(255), nullable=False)
    default_time_range = db.Column(db.String(64), nullable=False, default="7d")
    include_keywords = db.Column(db.Text, nullable=False, default="")
    exclude_keywords = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="saved_queries")


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    if not user_id:
        return None
    return db.session.get(User, int(user_id))

