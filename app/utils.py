from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def normalize_keywords(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        items = value
    else:
        items = value.split(",")
    normalized = sorted({chunk.strip().lower() for chunk in items if chunk and chunk.strip()})
    return normalized


def hash_text(text: str) -> str:
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()


def build_params_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_time_range(time_range: str, custom_start: str | None = None, custom_end: str | None = None) -> tuple[datetime, datetime]:
    now = utcnow()

    mapping = {
        "24h": timedelta(hours=24),
        "7d": timedelta(days=7),
        "30d": timedelta(days=30),
    }

    if time_range in mapping:
        return now - mapping[time_range], now

    if time_range == "custom" and custom_start and custom_end:
        start = datetime.fromisoformat(custom_start.replace("Z", ""))
        end = datetime.fromisoformat(custom_end.replace("Z", ""))
        if start > end:
            raise ValueError("custom_start must be before custom_end")
        return start, end

    raise ValueError("Unsupported time_range. Use 24h, 7d, 30d, or custom.")


def truncate_text(value: str, limit: int = 180) -> str:
    if len(value) <= limit:
        return value
    return f"{value[: limit - 1]}…"

