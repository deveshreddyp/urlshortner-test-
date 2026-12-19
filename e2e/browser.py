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
    page.set_default_timeout(18000)
    loc = page.locator
    health = page.request.get(base + "/health")
    assert health.ok and health.json()["status"] == "healthy"
    page.goto(base + "/dashboard")
    expect(loc("#logout-btn")).to_be_hidden()
    expect(page).to_have_title("vkurl — URL Dashboard")
    assert page.request.head(base+"/health").status == 200
    assert page.request.get(base+"/favicon.ico").status == 200
    assert page.request.get(base+"/api/urls").status == 401
    assert page.request.get(base+"/api/export.csv").status == 401
    for bad in ["a@@example.com", "wrong@domain", "a..b@example.com", "bad@.example.com"]:
        page.fill("#auth-email", bad)
        page.click("#auth-submit-btn")
        expect(loc("#auth-message")).to_contain_text("valid email")
    page.click("#auth-toggle-btn")
    page.fill("#auth-email", email)
    page.fill("#auth-password", password)
    page.click("#auth-submit-btn")
    expect(loc("#dashboard-content")).to_be_visible()
    print("Registration passed")
    page.fill("#search-input", "impossible-filter")
    page.click("#toggle-options")
    page.fill("#alias", key)
    page.fill("#expiry", (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"))
    page.fill("#url-input", base + "/health")
    page.click("#shorten-btn")
    expect(loc("#urls-table a")).to_have_text(base + "/" + key)
    assert loc("#alias").input_value() == ""
    page.context.grant_permissions(["clipboard-read","clipboard-write"],origin=base)
    page.click(".copy-btn")
    expect(loc(".copy-btn")).to_have_text("Copied!")
    assert page.evaluate("navigator.clipboard.readText()") == base + "/" + key
    page.click("#toggle-options")
    page.fill("#alias",key)
    page.fill("#url-input",base + "/docs")
    with page.expect_response(lambda r:r.url.endswith("/api/shorten")) as collision:
        page.click("#shorten-btn")
    assert collision.value.status == 409
    page.fill("#alias","")
    page.fill("#expiry","2020-01-01T00:00")
    with page.expect_response(lambda r:r.url.endswith("/api/shorten")) as past:
        page.click("#shorten-btn")
    assert past.value.status == 422
    page.reload()
    expect(loc("#urls-table a")).to_have_text(base + "/" + key)
    print("Branding, favicon, HEAD, anonymous denial, clipboard, alias collision, past expiry, reload passed")
    for _ in range(2):
        with page.expect_popup() as popup:
            page.click("#urls-table a")
        child = popup.value
        child.wait_for_url(base + "/health")
        child.close()
    page.click("#refresh-btn")
    expect(loc("#total-clicks")).to_have_text("2")
    page.click(".trend")
    expect(loc(".analytics-card")).to_be_visible()
    page.select_option("#analytics-select", key)
    expect(loc("#period-clicks")).to_have_text("2")
    page.select_option("#analytics-range", "7")
    with page.expect_download() as item:
        page.get_by_text("Export matching links", exact=False).click()
    rows = list(csv.DictReader(item.value.path().read_text().splitlines()))
    assert len(rows) == 7 and sum(int(r["clicks"]) for r in rows) == 2
    page.get_by_role("link", name="QR codes").click()
    with page.expect_download() as item:
        page.click(".qr-download")
    assert b"<svg" in item.value.path().read_bytes()
    print("Redirects, analytics, CSV and QR passed")
    page.get_by_role("link", name="Links", exact=True).click()
    def action(name):
        page.click("summary")
        page.get_by_role("button", name=name, exact=True).click()
    action("Pause")
    expect(loc(".status")).to_have_text("Paused")
    page.click('[data-state="paused"]')
    expect(loc('[data-state="paused"]')).to_have_attribute("aria-pressed","true")
    assert page.request.get(base + "/" + key).status == 404
    action("Resume")
    expect(loc("#urls-table")).to_contain_text("No matching")
    page.click('[data-state="all"]')
    expect(loc(".status")).to_have_text("Active")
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
    page.click("summary")
    assert loc(".delete-btn").bounding_box()["x"] < 390
    expect(loc("#url-input")).to_be_visible()
    page.set_viewport_size({"width":1280,"height":900})
    page.click("#toggle-options")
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
    action("Delete")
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
