from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any

from flask import current_app
from sqlalchemy import func

from .extensions import cache, db
from .models import Post, SearchRun, User
from .sentiment import analyze_sentiment
from .utils import (
    build_params_hash,
    hash_text,
    normalize_keywords,
    parse_time_range,
    truncate_text,
    utcnow,
)


def _serialize_run(run: SearchRun) -> dict[str, Any]:
    return {
        "search_id": run.id,
        "summary": {
            "query": run.query,
            "time_range": run.time_range,
            "total_items": run.total_count,
            "avg_sentiment": round(float(run.avg_sentiment or 0.0), 4),
            "pos_count": run.pos_count,
            "neu_count": run.neu_count,
            "neg_count": run.neg_count,
            "last_updated": run.last_updated_at.isoformat() if run.last_updated_at else None,
            "last_refreshed_at": run.last_refreshed_at.isoformat() if run.last_refreshed_at else None,
            "data_source_note": "Results are generated from a local demo corpus and stored analysis data unless an external source is configured.",
        },
        "filters": {
            "include_keywords": normalize_keywords(run.include_keywords),
            "exclude_keywords": normalize_keywords(run.exclude_keywords),
            "sentiment": run.sentiment_filter,
            "max_items": run.max_items,
            "custom_start": run.custom_start.isoformat() if run.custom_start else None,
            "custom_end": run.custom_end.isoformat() if run.custom_end else None,
        },
        "charts": {
            "distribution": run.distribution_series or [],
            "trend": run.trend_series or [],
            "volume": run.volume_series or [],
        },
        "samples": {
            "most_positive": run.sample_positive or [],
            "most_negative": run.sample_negative or [],
        },
    }


def _demo_texts(query: str, max_items: int) -> list[dict[str, Any]]:
    now = utcnow()
    positive = [
        "{query} launch looks excellent and performance is amazing.",
        "Love how {query} keeps getting better every release.",
        "The new {query} flow is fast, reliable, and awesome.",
        "Great results from {query} after the latest update.",
    ]
    neutral = [
        "People are discussing {query} and sharing mixed details.",
        "New thread about {query} compares several approaches.",
        "{query} had a product update announced today.",
        "A long discussion mentions {query} with no clear sentiment.",
    ]
    negative = [
        "Some users report {query} is slow and broken in places.",
        "{query} had bugs after rollout and people are angry.",
        "Feedback says {query} experience was terrible this week.",
        "A few reviews call {query} the worst update so far.",
    ]

    bucket = [positive, neutral, negative]
    seed = sum(ord(ch) for ch in query) % 31
    output: list[dict[str, Any]] = []
    limit = min(max(max_items, 30), 500)
    for i in range(limit):
        template_group = bucket[(i + seed) % 3]
        template = template_group[(i + seed) % len(template_group)]
        text = f"{template.format(query=query)} Sample #{i + 1}."
        created_at = now - timedelta(hours=(i * 3) % (24 * 30), minutes=(i * 7) % 59)
        output.append({"text": text, "created_at": created_at})
    return output


def _apply_keyword_filters(base_query, include_keywords: list[str], exclude_keywords: list[str]):
    dialect = db.session.bind.dialect.name if db.session.bind else "sqlite"

    if dialect == "postgresql":
        for word in include_keywords:
            base_query = base_query.filter(
                func.to_tsvector("english", func.coalesce(Post.text, "")).op("@@")(
                    func.plainto_tsquery("english", word)
                )
            )
        for word in exclude_keywords:
            base_query = base_query.filter(
                ~func.to_tsvector("english", func.coalesce(Post.text, "")).op("@@")(
                    func.plainto_tsquery("english", word)
                )
            )
        return base_query

    for word in include_keywords:
        base_query = base_query.filter(Post.text.ilike(f"%{word}%"))
    for word in exclude_keywords:
        base_query = base_query.filter(~Post.text.ilike(f"%{word}%"))
    return base_query


def _ensure_posts_exist(query: str, max_items: int) -> None:
    existing_count = db.session.query(func.count(Post.id)).filter(Post.query == query).scalar() or 0
    if existing_count >= max_items:
        return

    corpus = _demo_texts(query, max_items)
    hashes = [hash_text(item["text"]) for item in corpus]
    known = {
        row.text_hash
        for row in db.session.query(Post.text_hash)
        .filter(Post.query == query, Post.text_hash.in_(hashes))
        .all()
    }

    inserts = []
    for item in corpus:
        text = item["text"]
        text_digest = hash_text(text)
        if text_digest in known:
            continue
        score, label = analyze_sentiment(text)
        inserts.append(
            Post(
                source="demo_dataset",
                query=query,
                text=text,
                text_hash=text_digest,
                created_at=item["created_at"],
                sentiment_score=score,
                sentiment_label=label,
                analyzed_at=utcnow(),
                language="en",
            )
        )

    if inserts:
        db.session.add_all(inserts)
        db.session.commit()


def _filtered_posts_for_params(
    *,
    query: str,
    time_range: str,
    include_keywords: list[str],
    exclude_keywords: list[str],
    sentiment_filter: str | None,
    max_items: int,
    custom_start: str | None,
    custom_end: str | None,
):
    start, end = parse_time_range(time_range, custom_start=custom_start, custom_end=custom_end)

    q = (
        db.session.query(Post)
        .filter(Post.query == query)
        .filter(Post.created_at >= start)
        .filter(Post.created_at <= end)
    )

    if sentiment_filter in {"pos", "neu", "neg"}:
        q = q.filter(Post.sentiment_label == sentiment_filter)

    q = _apply_keyword_filters(q, include_keywords, exclude_keywords)

    return q.order_by(Post.created_at.asc()).limit(max_items).all(), start, end


def _build_analytics(posts: list[Post]) -> dict[str, Any]:
    total = len(posts)
    if total == 0:
        return {
            "total_count": 0,
            "avg_sentiment": 0.0,
            "pos_count": 0,
            "neu_count": 0,
            "neg_count": 0,
            "distribution": [
                {"label": "pos", "count": 0},
                {"label": "neu", "count": 0},
                {"label": "neg", "count": 0},
            ],
            "trend": [],
            "volume": [],
            "sample_positive": [],
            "sample_negative": [],
            "last_updated": None,
        }

    pos_count = sum(1 for p in posts if p.sentiment_label == "pos")
    neu_count = sum(1 for p in posts if p.sentiment_label == "neu")
    neg_count = sum(1 for p in posts if p.sentiment_label == "neg")
    avg_sentiment = round(sum(float(p.sentiment_score or 0.0) for p in posts) / total, 4)

    trend_map: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    volume_map: dict[str, int] = defaultdict(int)
    for post in posts:
        key = post.created_at.date().isoformat()
        trend_map[key][0] += float(post.sentiment_score or 0.0)
        trend_map[key][1] += 1
        volume_map[key] += 1

    trend = [
        {"time": key, "avg_sentiment": round(total_score / count, 4)}
        for key, (total_score, count) in sorted(trend_map.items())
        if count > 0
    ]
    volume = [{"time": key, "count": count} for key, count in sorted(volume_map.items())]

    top_positive = sorted(posts, key=lambda p: p.sentiment_score, reverse=True)[:5]
    top_negative = sorted(posts, key=lambda p: p.sentiment_score)[:5]

    return {
        "total_count": total,
        "avg_sentiment": avg_sentiment,
        "pos_count": pos_count,
        "neu_count": neu_count,
        "neg_count": neg_count,
        "distribution": [
            {"label": "pos", "count": pos_count},
            {"label": "neu", "count": neu_count},
            {"label": "neg", "count": neg_count},
        ],
        "trend": trend,
        "volume": volume,
        "sample_positive": [
            {
                "id": p.id,
                "score": p.sentiment_score,
                "label": p.sentiment_label,
                "created_at": p.created_at.isoformat(),
                "text": truncate_text(p.text),
            }
            for p in top_positive
        ],
        "sample_negative": [
            {
                "id": p.id,
                "score": p.sentiment_score,
                "label": p.sentiment_label,
                "created_at": p.created_at.isoformat(),
                "text": truncate_text(p.text),
            }
            for p in top_negative
        ],
        "last_updated": max((p.analyzed_at for p in posts), default=None),
    }


def perform_search(payload: dict[str, Any], user: User | None) -> dict[str, Any]:
    query = (payload.get("query") or "").strip()
    if not query:
        raise ValueError("query is required")

    time_range = (payload.get("time_range") or "7d").strip()
    include_keywords = normalize_keywords(payload.get("include_keywords"))
    exclude_keywords = normalize_keywords(payload.get("exclude_keywords"))
    sentiment_filter = payload.get("sentiment_label") or None
    max_items = min(max(int(payload.get("max_items") or 200), 10), 1000)
    custom_start = payload.get("custom_start")
    custom_end = payload.get("custom_end")

    user_scope = f"user:{user.id}" if user else "anon"
    signature = {
        "query": query.lower(),
        "time_range": time_range,
        "include_keywords": include_keywords,
        "exclude_keywords": exclude_keywords,
        "sentiment_filter": sentiment_filter,
        "max_items": max_items,
        "custom_start": custom_start,
        "custom_end": custom_end,
        "user_scope": user_scope,
    }
    params_hash = build_params_hash(signature)

    ttl = int(current_app.config.get("SEARCH_CACHE_TTL_SECONDS", 900))
    cache_key = f"search:{params_hash}"
    cached_run_id = cache.get(cache_key)
    if cached_run_id:
        run = db.session.get(SearchRun, int(cached_run_id))
        if run:
            return _serialize_run(run)

    run = db.session.query(SearchRun).filter_by(params_hash=params_hash).first()
    now = utcnow()
    if run and run.last_refreshed_at and now - run.last_refreshed_at <= timedelta(seconds=ttl):
        cache.set(cache_key, run.id, timeout=ttl)
        return _serialize_run(run)

    _ensure_posts_exist(query=query, max_items=max_items)
    posts, start, end = _filtered_posts_for_params(
        query=query,
        time_range=time_range,
        include_keywords=include_keywords,
        exclude_keywords=exclude_keywords,
        sentiment_filter=sentiment_filter,
        max_items=max_items,
        custom_start=custom_start,
        custom_end=custom_end,
    )
    analytics = _build_analytics(posts)

    if not run:
        run = SearchRun(
            user_id=user.id if user else None,
            user_scope=user_scope,
            query=query,
            time_range=time_range,
            custom_start=start if time_range == "custom" else None,
            custom_end=end if time_range == "custom" else None,
            include_keywords=",".join(include_keywords),
            exclude_keywords=",".join(exclude_keywords),
            sentiment_filter=sentiment_filter,
            max_items=max_items,
            params_hash=params_hash,
            created_at=now,
        )
        db.session.add(run)

    run.total_count = analytics["total_count"]
    run.avg_sentiment = analytics["avg_sentiment"]
    run.pos_count = analytics["pos_count"]
    run.neu_count = analytics["neu_count"]
    run.neg_count = analytics["neg_count"]
    run.distribution_series = analytics["distribution"]
    run.trend_series = analytics["trend"]
    run.volume_series = analytics["volume"]
    run.sample_positive = analytics["sample_positive"]
    run.sample_negative = analytics["sample_negative"]
    run.last_updated_at = analytics["last_updated"]
    run.last_refreshed_at = now
    db.session.commit()

    cache.set(cache_key, run.id, timeout=ttl)
    return _serialize_run(run)


def get_search(search_id: int, user: User | None) -> dict[str, Any]:
    run = db.session.get(SearchRun, search_id)
    if not run:
        raise LookupError("search run not found")
    if run.user_id and (not user or run.user_id != user.id):
        raise PermissionError("forbidden")
    return _serialize_run(run)


def posts_for_search(search_id: int, user: User | None) -> list[Post]:
    run = db.session.get(SearchRun, search_id)
    if not run:
        raise LookupError("search run not found")
    if run.user_id and (not user or run.user_id != user.id):
        raise PermissionError("forbidden")

    include_keywords = normalize_keywords(run.include_keywords)
    exclude_keywords = normalize_keywords(run.exclude_keywords)

    custom_start = run.custom_start.isoformat() if run.custom_start else None
    custom_end = run.custom_end.isoformat() if run.custom_end else None

    posts, _, _ = _filtered_posts_for_params(
        query=run.query,
        time_range=run.time_range,
        include_keywords=include_keywords,
        exclude_keywords=exclude_keywords,
        sentiment_filter=run.sentiment_filter,
        max_items=run.max_items,
        custom_start=custom_start,
        custom_end=custom_end,
    )
    return posts

