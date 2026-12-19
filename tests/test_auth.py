def register_and_login(test_client, email, password):
    register_response = test_client.post("/api/auth/register", json={"email": email, "password": password})
    assert register_response.status_code == 201
    login_response = test_client.post("/api/auth/login", data={"username": email, "password": password})
    assert login_response.status_code == 200
    return login_response.json()["access_token"]


def test_register_and_login(test_client):
    token = register_and_login(test_client, "user1@example.com", "securepassword123")
    response = test_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "user1@example.com"


def test_duplicate_registration(test_client):
    payload = {"email": "duplicate@example.com", "password": "securepassword123"}
    test_client.post("/api/auth/register", json=payload)
    response = test_client.post("/api/auth/register", json=payload)
    assert response.status_code == 409


def test_invalid_login(test_client):
    test_client.post("/api/auth/register", json={"email": "login@example.com", "password": "securepassword123"})
    response = test_client.post("/api/auth/login", data={"username": "login@example.com", "password": "wrongpassword"})
    assert response.status_code == 401


def test_unauthenticated_url_creation(test_client):
    response = test_client.post("/api/shorten", json={"url": "https://example.com"})
    assert response.status_code == 401


def test_url_ownership_isolation(test_client):
    token1 = register_and_login(test_client, "owner1@example.com", "securepassword123")
    token2 = register_and_login(test_client, "owner2@example.com", "securepassword123")
    headers1 = {"Authorization": f"Bearer {token1}"}
    headers2 = {"Authorization": f"Bearer {token2}"}

    create_response = test_client.post("/api/shorten", json={"url": "https://example.com/owner1"}, headers=headers1)
    assert create_response.status_code == 201
    short_code = create_response.json()["short_code"]

    assert test_client.get(f"/api/urls/{short_code}", headers=headers1).status_code == 200
    assert test_client.get(f"/api/urls/{short_code}", headers=headers2).status_code == 404

    path = f"/api/urls/{short_code}"
    assert test_client.patch(path, json={"enabled": False}, headers=headers2).status_code == 404
    assert test_client.get(path + "/qr", headers=headers2).status_code == 404
    assert test_client.get(f"/api/analytics/{short_code}/advanced", headers=headers2).status_code == 404

    owner1_list = test_client.get("/api/urls", headers=headers1).json()
    owner2_list = test_client.get("/api/urls", headers=headers2).json()
    assert any(item["short_code"] == short_code for item in owner1_list)
    assert all(item["short_code"] != short_code for item in owner2_list)

    assert test_client.delete(f"/api/urls/{short_code}", headers=headers2).status_code == 404
    assert test_client.delete(f"/api/urls/{short_code}", headers=headers1).status_code == 200
