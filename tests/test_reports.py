import csv
from datetime import datetime, timezone, timedelta
from app.models import URL, User, ClickEvent


def test_reports(auth_client, test_db):
    db = test_db
    owner = db.query(User).one()
    stranger = User(email="other@example.org", hashed_password="unused")
    db.add(stranger)
    db.flush()
    links = [URL(user_id=owner.id, short_code=f"Tag_{i}", original_url="https://example.org/") for i in range(26)]
    db.add_all(links + [URL(user_id=stranger.id, short_code="Tag_other", original_url="https://example.org/")])
    db.flush()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for age in [0, 0, 7, 30]:
        db.add(ClickEvent(url_id=links[1].id, clicked_at=now-timedelta(days=age)))
    links[1].click_count = 4
    db.commit()
    c = auth_client
    assert len(c.get("/api/urls").json()) == 25
    assert c.get("/api/urls?limit=101").status_code == 422
    response = c.get("/api/urls?q=tag_1&offset=10&limit=10")
    assert len(response.json()) == 1
    assert response.headers["x-account-links"] == "26"
    assert response.headers["x-account-clicks"] == "4"
    assert response.headers["x-matching-links"] == "11"
    assert c.get("/api/urls?q=%25").json() == []
    for days, expected in [(7,2), (14,3), (30,3)]:
        r = c.get(f"/api/export.csv?q=tag_&days={days}")
        rows = list(csv.DictReader(r.text.splitlines()))
        assert len(rows) == 26 * days
        assert all(row["short_code"] != "Tag_other" for row in rows)
        assert sum(int(row["clicks"]) for row in rows) == expected
        assert len({row["date_utc"] for row in rows}) == days
    assert len(c.get("/api/export.csv?q=tag_1&days=7").text.splitlines()) == 78
    assert c.get("/api/export.csv?days=8").status_code == 422


def test_private_export(test_client):
    assert test_client.get("/api/export.csv").status_code == 401


def test_status_and_trends(auth_client, test_db):
    c = auth_client
    for code in ["active-link", "paused-link", "expired-link"]:
        assert c.post("/api/shorten", json={"url":"https://example.org/", "alias":code}).status_code == 201
    assert c.get("/active-link", follow_redirects=False).status_code == 302
    assert c.patch("/api/urls/paused-link", json={"enabled":False}).is_success
    test_db.query(URL).filter_by(short_code="expired-link").one().expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    test_db.commit()
    for state in ["active", "paused", "expired"]:
        r = c.get("/api/urls",params={"state":state})
        assert r.headers["x-count-all"] == "3"
        assert r.headers["x-matching-links"] == "1"
        item, = r.json()
        assert item["short_code"] == state + "-link"
        assert item["week"] == [0]*6 + [int(state == "active")]
        rows = list(csv.DictReader(c.get("/api/export.csv",params={"days":7,"state":state}).text.splitlines()))
        assert [row["short_code"] for row in rows] == [item["short_code"]]*7
        assert [int(row["clicks"]) for row in rows] == item["week"]
    assert c.get("/api/urls?state=other").status_code == 422
