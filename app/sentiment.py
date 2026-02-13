from __future__ import annotations

POSITIVE_WORDS = {
    "good",
    "great",
    "love",
    "excellent",
    "awesome",
    "happy",
    "win",
    "improved",
    "fast",
    "amazing",
    "best",
    "positive",
    "reliable",
}

NEGATIVE_WORDS = {
    "bad",
    "terrible",
    "hate",
    "awful",
    "slow",
    "broken",
    "bug",
    "bugs",
    "worst",
    "angry",
    "sad",
    "negative",
    "fail",
    "failing",
}


def analyze_sentiment(text: str) -> tuple[float, str]:
    tokens = [t.strip(".,!?;:'\"()[]{}").lower() for t in text.split() if t.strip()]
    if not tokens:
        return 0.0, "neu"

    pos = sum(1 for token in tokens if token in POSITIVE_WORDS)
    neg = sum(1 for token in tokens if token in NEGATIVE_WORDS)

    score = (pos - neg) / max(len(tokens), 1)
    score = max(min(score * 5.0, 1.0), -1.0)

    if score > 0.12:
        label = "pos"
    elif score < -0.12:
        label = "neg"
    else:
        label = "neu"

    return round(score, 4), label

