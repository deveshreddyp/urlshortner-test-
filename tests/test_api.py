from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event
from time import sleep

import pytest
from redis.exceptions import TimeoutError as RedisTimeout
from sqlalchemy import event

from app.cache import redis_client
from app.models import ClickEvent, URL


DESTINATION = "https://example.org/target"


def create_link(client):
    response = client.post("/api/shorten", json={"url": DESTINATION})
    assert response.status_code == 201, response.text
    return response.json()["short_code"]


def assert_clicks(db, code, expected):
    link = db.query(URL).filter_by(short_code=code).one()
    assert link.click_count == expected
    assert db.query(ClickEvent).filter_by(url_id=link.id).count() == expected


@pytest.mark.parametrize("cache", ["warm", "stale", "write_timeout"])
def test_concurrent_clicks(auth_client, test_db, monkeypatch, cache):
    code = create_link(auth_client)
    # Public visitors follow the link without the owner's credentials.
    del auth_client.headers["Authorization"]
    key = f"url:{code}"
    if cache == "write_timeout":
        def fail_write(*args, **kwargs):
            sleep(0.02)
            raise RedisTimeout("Simulated slow write")

        monkeypatch.setattr(redis_client, "set", fail_write)
    else:
        redis_client.set(key, DESTINATION if cache == "warm" else "https://example.org/old")

    def redirect(_):
        response = auth_client.get(f"/{code}", follow_redirects=False)
        assert response.status_code == 302
        assert response.headers["location"] == DESTINATION

    with ThreadPoolExecutor(max_workers=16) as pool:
        list(pool.map(redirect, range(64)))

    assert_clicks(test_db, code, 64)
    if cache != "write_timeout":
        assert redis_client.get(key) == DESTINATION


def test_click_committed_before_cache_fill(auth_client, test_db, monkeypatch):
    code = create_link(auth_client)
    started, release = Event(), Event()
    original_set = redis_client.set

    def blocked_set(*args, **kwargs):
        started.set()
        assert release.wait(timeout=10)
        return original_set(*args, **kwargs)

    monkeypatch.setattr(redis_client, "set", blocked_set)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(auth_client.get, f"/{code}", follow_redirects=False)
        try:
            assert started.wait(timeout=10)
            # A separate DB session must see both writes while Redis is blocked.
            assert_clicks(test_db, code, 1)
        finally:
            release.set()
        assert pending.result().status_code == 302


def test_failed_commit_does_not_fill_cache(auth_client, test_db):
    code = create_link(auth_client)
    session_type = type(test_db)

    def reject_commit(session):
        raise RuntimeError("Simulated commit failure")

    event.listen(session_type, "before_commit", reject_commit)
    try:
        with pytest.raises(RuntimeError, match="Simulated commit failure"):
            auth_client.get(f"/{code}", follow_redirects=False)
    finally:
        event.remove(session_type, "before_commit", reject_commit)

    assert redis_client.get(f"url:{code}") is None
    assert_clicks(test_db, code, 0)


@pytest.mark.parametrize("status", [404, 410])
def test_inactive_cached_link_records_no_click(auth_client, test_db, status):
    code = create_link(auth_client)
    link = test_db.query(URL).filter_by(short_code=code).one()
    if status == 404:
        link.enabled = False
    else:
        link.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    test_db.commit()
    redis_client.set(f"url:{code}", DESTINATION)

    response = auth_client.get(f"/{code}", follow_redirects=False)
    assert response.status_code == status
    assert redis_client.get(f"url:{code}") is None
    assert_clicks(test_db, code, 0)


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
