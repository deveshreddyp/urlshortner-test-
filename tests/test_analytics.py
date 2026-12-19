from datetime import datetime, timezone


def test_advanced_analytics(auth_client):
    create_response = auth_client.post(
        "/api/shorten", json={"url": "https://example.com/analytics-test"}
    )
    assert create_response.status_code in (200, 201), create_response.text
    short_code = create_response.json()["short_code"]

    for _ in range(2):
        response = auth_client.get(f"/{short_code}", follow_redirects=False)
        assert response.status_code == 302

    analytics_response = auth_client.get(f"/api/analytics/{short_code}/advanced")
    assert analytics_response.status_code == 200, analytics_response.text
    data = analytics_response.json()
    assert data["short_code"] == short_code
    assert data["total_clicks"] == 2
    assert len(data["daily_clicks"]) == 30

    today = datetime.now(timezone.utc).date().isoformat()
    today_entry = next(item for item in data["daily_clicks"] if item["date"] == today)
    assert today_entry["clicks"] == 2


def test_advanced_analytics_unknown_code(auth_client):
    response = auth_client.get("/api/analytics/nonexistent/advanced")
    assert response.status_code == 404
