def test_create_short_url(auth_client):
    response = auth_client.post("/api/shorten", json={"url": "https://www.google.com"})
    assert response.status_code in (200, 201), response.text
    data = response.json()
    assert "short_code" in data and "short_url" in data


def test_invalid_url(auth_client):
    response = auth_client.post("/api/shorten", json={"url": "not-a-valid-url"})
    assert response.status_code == 422


def test_unknown_short_code(test_client):
    response = test_client.get("/nonexistentcode", follow_redirects=False)
    assert response.status_code == 404


def test_rate_limit(auth_client):
    for i in range(5):
        response = auth_client.post("/api/shorten", json={"url": f"https://example.com/{i}"})
        assert response.status_code in (200, 201), response.text

    response = auth_client.post("/api/shorten", json={"url": "https://example.com/blocked"})
    assert response.status_code == 429
