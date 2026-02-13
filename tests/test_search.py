from app.models import SearchRun


def test_search_caching_reuse(client, app):
    payload = {
        "query": "openai",
        "time_range": "7d",
        "include_keywords": "launch",
        "exclude_keywords": "spam",
        "max_items": 120,
    }

    first = client.post("/api/search", json=payload)
    assert first.status_code == 200
    first_json = first.get_json()
    first_id = first_json["search_id"]

    second = client.post("/api/search", json=payload)
    assert second.status_code == 200
    second_json = second.get_json()
    second_id = second_json["search_id"]

    assert first_id == second_id

    with app.app_context():
        from app.extensions import db

        runs = db.session.query(SearchRun).all()
        assert len(runs) == 1


def test_deterministic_analytics(client):
    payload = {
        "query": "react",
        "time_range": "30d",
        "include_keywords": "",
        "exclude_keywords": "",
        "max_items": 180,
    }

    first = client.post("/api/search", json=payload)
    assert first.status_code == 200
    first_json = first.get_json()

    second = client.post("/api/search", json=payload)
    assert second.status_code == 200
    second_json = second.get_json()

    assert first_json["summary"]["total_items"] == second_json["summary"]["total_items"]
    assert first_json["summary"]["avg_sentiment"] == second_json["summary"]["avg_sentiment"]
    assert first_json["charts"]["distribution"] == second_json["charts"]["distribution"]
    assert first_json["charts"]["trend"] == second_json["charts"]["trend"]
    assert first_json["charts"]["volume"] == second_json["charts"]["volume"]

