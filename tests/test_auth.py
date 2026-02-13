def test_register_login_logout_flow(client):
    register = client.post(
        "/api/auth/register",
        json={"email": "user@example.com", "password": "password123"},
    )
    assert register.status_code == 201
    assert register.get_json()["user"]["email"] == "user@example.com"

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "user@example.com"

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200

    me_after_logout = client.get("/api/me")
    assert me_after_logout.status_code == 200
    assert me_after_logout.get_json()["user"] is None

    login = client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "password123"},
    )
    assert login.status_code == 200


def test_register_validation_errors(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "invalid", "password": "123"},
    )
    assert response.status_code == 400
    payload = response.get_json()
    assert "errors" in payload
    assert "email" in payload["errors"]
    assert "password" in payload["errors"]

