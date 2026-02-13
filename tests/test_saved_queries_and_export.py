def _register_and_login(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "owner@example.com", "password": "password123"},
    )
    assert response.status_code == 201


def test_saved_queries_crud_and_export(client):
    _register_and_login(client)

    search = client.post(
        "/api/search",
        json={"query": "flask", "time_range": "7d", "max_items": 100},
    )
    assert search.status_code == 200
    search_id = search.get_json()["search_id"]

    save = client.post(
        "/api/saved-queries",
        json={
            "query": "flask",
            "default_time_range": "7d",
            "include_keywords": "api",
            "exclude_keywords": "spam",
        },
    )
    assert save.status_code == 201
    saved_id = save.get_json()["id"]

    listing = client.get("/api/saved-queries")
    assert listing.status_code == 200
    assert len(listing.get_json()["items"]) == 1

    export_csv = client.get(f"/api/export/{search_id}?format=csv")
    assert export_csv.status_code == 200
    assert "text/csv" in export_csv.headers.get("Content-Type", "")

    delete = client.delete(f"/api/saved-queries/{saved_id}")
    assert delete.status_code == 200

    listing_after = client.get("/api/saved-queries")
    assert listing_after.status_code == 200
    assert listing_after.get_json()["items"] == []

