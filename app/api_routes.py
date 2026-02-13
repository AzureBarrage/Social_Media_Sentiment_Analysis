from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, request
from flask_login import current_user, login_required
from sqlalchemy import text

from .analysis_service import get_search, perform_search, posts_for_search
from .extensions import db, limiter
from .models import SavedQuery, SearchRun

api_bp = Blueprint("api", __name__)


@api_bp.get("/health")
def health():
    db.session.execute(text("SELECT 1"))
    return {"status": "ok"}, 200


@api_bp.get("/docs")
def docs():
    return {
        "name": "Twitter Sentiment Analysis API",
        "data_source": "Local dataset / stored text analysis unless external provider integration is explicitly configured.",
        "endpoints": [
            "POST /api/search",
            "GET /api/search/<search_id>",
            "GET /api/health",
            "POST /api/auth/register",
            "POST /api/auth/login",
            "POST /api/auth/logout",
            "GET /api/me",
            "POST /api/saved-queries",
            "GET /api/saved-queries",
            "DELETE /api/saved-queries/<id>",
            "GET /api/export/<search_id>?format=csv|json",
        ],
    }


@api_bp.post("/search")
@limiter.limit("120 per minute")
def search():
    payload = request.get_json(silent=True) or {}
    user = current_user if current_user.is_authenticated else None
    try:
        result = perform_search(payload, user=user)
    except ValueError as exc:
        return {"error": str(exc)}, 400
    return result, 200


@api_bp.get("/search/<int:search_id>")
def search_by_id(search_id: int):
    user = current_user if current_user.is_authenticated else None
    try:
        result = get_search(search_id, user=user)
    except LookupError:
        return {"error": "Search run not found"}, 404
    except PermissionError:
        return {"error": "Forbidden"}, 403
    return result, 200


@api_bp.get("/history")
@login_required
def history():
    runs = (
        db.session.query(SearchRun)
        .filter_by(user_id=current_user.id)
        .order_by(SearchRun.created_at.desc())
        .limit(50)
        .all()
    )
    data = [
        {
            "id": run.id,
            "query": run.query,
            "time_range": run.time_range,
            "created_at": run.created_at.isoformat(),
            "last_refreshed_at": run.last_refreshed_at.isoformat() if run.last_refreshed_at else None,
            "total_count": run.total_count,
            "avg_sentiment": run.avg_sentiment,
        }
        for run in runs
    ]
    return {"items": data}, 200


@api_bp.post("/saved-queries")
@login_required
def save_query():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or "").strip()
    if not query:
        return {"error": "query is required"}, 400

    record = SavedQuery(
        user_id=current_user.id,
        query=query,
        default_time_range=(payload.get("default_time_range") or "7d").strip(),
        include_keywords=(payload.get("include_keywords") or "").strip(),
        exclude_keywords=(payload.get("exclude_keywords") or "").strip(),
    )
    db.session.add(record)
    db.session.commit()
    return {
        "id": record.id,
        "query": record.query,
        "default_time_range": record.default_time_range,
        "include_keywords": record.include_keywords,
        "exclude_keywords": record.exclude_keywords,
        "created_at": record.created_at.isoformat(),
    }, 201


@api_bp.get("/saved-queries")
@login_required
def list_saved_queries():
    records = (
        db.session.query(SavedQuery)
        .filter_by(user_id=current_user.id)
        .order_by(SavedQuery.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "query": row.query,
                "default_time_range": row.default_time_range,
                "include_keywords": row.include_keywords,
                "exclude_keywords": row.exclude_keywords,
                "created_at": row.created_at.isoformat(),
            }
            for row in records
        ]
    }, 200


@api_bp.delete("/saved-queries/<int:saved_id>")
@login_required
def delete_saved_query(saved_id: int):
    record = db.session.query(SavedQuery).filter_by(id=saved_id, user_id=current_user.id).first()
    if not record:
        return {"error": "Saved query not found"}, 404
    db.session.delete(record)
    db.session.commit()
    return {"ok": True}, 200


@api_bp.get("/export/<int:search_id>")
@login_required
def export_search(search_id: int):
    export_format = (request.args.get("format") or "csv").lower()
    try:
        posts = posts_for_search(search_id=search_id, user=current_user)
    except LookupError:
        return {"error": "Search run not found"}, 404
    except PermissionError:
        return {"error": "Forbidden"}, 403

    if export_format == "json":
        return {
            "items": [
                {
                    "id": item.id,
                    "query": item.query,
                    "text": item.text,
                    "sentiment_score": item.sentiment_score,
                    "sentiment_label": item.sentiment_label,
                    "created_at": item.created_at.isoformat(),
                }
                for item in posts
            ]
        }, 200

    if export_format != "csv":
        return {"error": "Unsupported format"}, 400

    csv_stream = io.StringIO()
    writer = csv.writer(csv_stream)
    writer.writerow(["id", "query", "text", "sentiment_score", "sentiment_label", "created_at"])
    for item in posts:
        writer.writerow(
            [
                item.id,
                item.query,
                item.text,
                item.sentiment_score,
                item.sentiment_label,
                item.created_at.isoformat(),
            ]
        )

    output = csv_stream.getvalue()
    headers = {"Content-Disposition": f"attachment; filename=search-{search_id}.csv"}
    return Response(output, mimetype="text/csv", headers=headers)

