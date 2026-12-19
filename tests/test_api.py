from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from app.main import app
from app.models import URL
from app.cache import redis_client

def test_concurrent_clicks(auth_client, test_db):
    create_response = auth_client.post("/api/shorten", json={"url": "https://example.com"})
    assert create_response.status_code == 201, create_response.text
    short_code = create_response.json()["short_code"]

    def make_request():
        with TestClient(app) as client:
            return client.get(f"/{short_code}", follow_redirects=False)

    with ThreadPoolExecutor(max_workers=5) as executor:
        responses = list(executor.map(lambda _: make_request(), range(10)))

    assert all(response.status_code == 302 for response in responses)
    test_db.expire_all()
    url_record = test_db.query(URL).filter(URL.short_code == short_code).first()
    assert url_record.click_count == 10


def test_redirect_nonexistent_url(test_client):
    response = test_client.get("/doesnotexist123", follow_redirects=False)
    assert response.status_code == 404


def test_delete_nonexistent_url(auth_client):
    response = auth_client.delete("/api/urls/doesnotexist123")
    assert response.status_code == 404


def test_redirect_expired_url_first(auth_client, test_db):
    expiry = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    create_response = auth_client.post(
        "/api/shorten", json={"url": "https://example.com", "expires_at": expiry}
    )
    assert create_response.status_code == 201, create_response.text
    short_code = create_response.json()["short_code"]

    record = test_db.query(URL).filter(URL.short_code == short_code).first()
    record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    test_db.commit()
    print("TEST DB EXPIRY:", record.expires_at)
    print("TEST DB NOW:", datetime.now(timezone.utc))
    redis_client.delete(f"url:{short_code}")

    # Expiry is checked on redirect; expect the link to be unavailable.
    response = auth_client.get(f"/{short_code}", follow_redirects=False)
    assert response.status_code == 410


def test_expired_url(auth_client):
    expiry = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    response = auth_client.post(
        "/api/shorten", json={"url": "https://example.com", "expires_at": expiry}
    )
    assert response.status_code == 422


def test_home(test_client):
    response = test_client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "vkurl API is running"}


def test_dashboard_stylesheet_is_served(test_client):
    dashboard_response = test_client.get("/dashboard")
    assert dashboard_response.status_code == 200
    assert 'href="/static/style.css"' in dashboard_response.text

    stylesheet_response = test_client.get("/static/style.css")
    assert stylesheet_response.status_code == 200
    assert "text/css" in stylesheet_response.headers["content-type"]
    assert ".dashboard {" in stylesheet_response.text
    assert ".create-card" in stylesheet_response.text


def test_shorten_url(auth_client):
    response = auth_client.post("/api/shorten", json={"url": "https://example.com"})
    assert response.status_code == 201, response.text
    data = response.json()
    assert "short_code" in data and "short_url" in data


def test_invalid_url(auth_client):
    response = auth_client.post("/api/shorten", json={"url": "not-a-valid-url"})
    assert response.status_code == 422


def test_redirect_url(auth_client):
    create_response = auth_client.post("/api/shorten", json={"url": "https://example.com"})
    assert create_response.status_code == 201, create_response.text
    short_code = create_response.json()["short_code"]
    response = auth_client.get(f"/{short_code}", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/"


def test_analytics(auth_client):
    create_response = auth_client.post("/api/shorten", json={"url": "https://example.com"})
    assert create_response.status_code == 201, create_response.text
    short_code = create_response.json()["short_code"]
    auth_client.get(f"/{short_code}", follow_redirects=False)
    response = auth_client.get(f"/api/analytics/{short_code}")
    assert response.status_code == 200
    assert response.json()["total_clicks"] == 1


def test_delete_url(auth_client):
    create_response = auth_client.post("/api/shorten", json={"url": "https://example.com"})
    assert create_response.status_code == 201, create_response.text
    short_code = create_response.json()["short_code"]
    response = auth_client.delete(f"/api/urls/{short_code}")
    assert response.status_code == 200
    redirect_response = auth_client.get(f"/{short_code}", follow_redirects=False)
    assert redirect_response.status_code == 404
def test_redirect_expired_url(auth_client, test_db):
    expiry = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()

    create_response = auth_client.post(
        "/api/shorten",
        json={"url": "https://example.com", "expires_at": expiry}
    )
    assert create_response.status_code == 201, create_response.text

    short_code = create_response.json()["short_code"]

    record = test_db.query(URL).filter(
        URL.short_code == short_code
    ).first()

    assert record is not None

    record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    test_db.commit()
    test_db.refresh(record)

    print("\nTEST EXPIRY:", record.expires_at)
    print("TEST CURRENT TIME:", datetime.now(timezone.utc))

    redis_client.delete(f"url:{short_code}")

    response = auth_client.get(
        f"/{short_code}",
        follow_redirects=False
    )

    print("RESPONSE STATUS:", response.status_code)
    print("RESPONSE BODY:", response.text)

    assert response.status_code == 410
def test_vkurl_brand_and_health(test_client):
    assert "<title>vkurl" in test_client.get("/dashboard").text
    assert test_client.get("/favicon.ico").headers["content-type"].startswith("image/svg+xml")
    assert test_client.head("/health").status_code == 200
    assert test_client.head("/").status_code == 200
