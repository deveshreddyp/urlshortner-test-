"""Run against a disposable Linkly deployment. Creates a unique test account."""
import csv
import os
from uuid import uuid4
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright, expect

base = os.getenv("LINKLY_BASE_URL", "http://127.0.0.1:8000")
key = uuid4().hex[:12]
email = key + "@example.org"
password = uuid4().hex
errors = []


def exercise(page):
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(6000)
    loc = page.locator
    health = page.request.get(base + "/health")
    assert health.ok and health.json()["status"] == "healthy"
    page.goto(base + "/dashboard")
    expect(loc("#logout-btn")).to_be_hidden()
    page.click("#auth-toggle-btn")
    page.fill("#auth-email", email)
    page.fill("#auth-password", password)
    page.click("#auth-submit-btn")
    expect(loc("#dashboard-content")).to_be_visible()
    print("Registration passed")
    page.fill("#search-input", "impossible-filter")
    page.fill("#alias", key)
    page.fill("#expiry", (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"))
    page.fill("#url-input", base + "/health")
    page.click("#shorten-btn")
    expect(loc("#urls-table a")).to_have_text(base + "/" + key)
    assert loc("#alias").input_value() == ""
    for _ in range(2):
        with page.expect_popup() as popup:
            page.click("#urls-table a")
        child = popup.value
        child.wait_for_url(base + "/health")
        child.close()
    page.click("#refresh-btn")
    expect(loc("#total-clicks")).to_have_text("2")
    page.select_option("#analytics-select", key)
    expect(loc("#period-clicks")).to_have_text("2")
    page.select_option("#analytics-range", "7")
    with page.expect_download() as item:
        page.get_by_text("Export matching links", exact=False).click()
    rows = list(csv.DictReader(item.value.path().read_text().splitlines()))
    assert len(rows) == 7 and sum(int(r["clicks"]) for r in rows) == 2
    with page.expect_download() as item:
        page.get_by_role("button", name="QR", exact=True).click()
    assert b"<svg" in item.value.path().read_bytes()
    print("Redirects, analytics, CSV and QR passed")
    def action(name):
        page.get_by_role("button", name=name, exact=True).click()
    action("Pause")
    expect(page.get_by_text("Resume", exact=True)).to_be_visible()
    assert page.request.get(base + "/" + key).status == 404
    action("Resume")
    expect(page.get_by_text("Pause", exact=True)).to_be_visible()
    page.once("dialog", lambda d: d.accept(base + "/docs"))
    action("Edit")
    expect(loc("#urls-table")).to_contain_text("/docs")
    assert page.request.get(base + "/" + key).url == base + "/docs"
    page.fill("#search-input", "no-match-here")
    expect(loc("#urls-table")).to_contain_text("No matching")
    page.fill("#search-input", key)
    expect(loc("#urls-table a")).to_have_count(1)
    if os.getenv("LINKLY_SCREENSHOTS"):
        page.screenshot(path=os.path.join(os.environ["LINKLY_SCREENSHOTS"], "desktop.png"), full_page=True)
    page.set_viewport_size({"width":390,"height":844})
    if os.getenv("LINKLY_SCREENSHOTS"):
        page.screenshot(path=os.path.join(os.environ["LINKLY_SCREENSHOTS"], "mobile.png"), full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert loc(".table-container").evaluate("(e) => e.scrollWidth <= e.clientWidth")
    assert chr(226) not in loc("body").inner_text()
    assert loc(".delete-btn").bounding_box()["x"] < 390
    expect(loc("#url-input")).to_be_visible()
    page.set_viewport_size({"width":1280,"height":900})
    page.fill("#alias", "unfinished")
    page.click("#logout-btn")
    expect(loc("#profile-email")).to_be_hidden()
    assert loc("#alias").input_value() == ""
    assert email not in loc("body").inner_text()
    page.fill("#auth-email", email)
    page.fill("#auth-password", password)
    page.click("#auth-submit-btn")
    expect(loc("#urls-table a")).to_have_count(1)
    page.once("dialog", lambda d: d.accept())
    page.click(".delete-btn")
    expect(loc("#total-links")).to_have_text("0")
    assert page.request.get(base + "/" + key).status == 404
    assert not errors, errors
    print("Pause, resume, edits, search, mobile visibility, re-login and delete passed")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("TEST_CHROMIUM"))
        page = browser.new_page()
        try:
            exercise(page)
        finally:
            print("Browser errors:", errors)
            browser.close()
