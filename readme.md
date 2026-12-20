# vkurl

[![Build and browser tests](https://github.com/varun20102005/urlshortner/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/varun20102005/urlshortner/actions/workflows/test.yml)

[Open vkurl](https://vkurl.onrender.com) · [Dashboard](https://vkurl.onrender.com/dashboard) · [API explorer](https://vkurl.onrender.com/docs) · [Service health](https://vkurl.onrender.com/health)

Shorten a URL, share it as a link or QR code, and track daily clicks. Each account has its own workspace. Anyone with an active short link can follow it without signing in.

![Desktop dashboard with a short link, click trend and management controls](docs/images/desktop.png)

## Using vkurl

1. Choose **Continue with Google** or register with an email address and password. If the same email already has a password account, enter your existing **vkurl password** to link Google.
2. Paste an HTTP or HTTPS destination. Leave the alias blank for a generated Base62 code or choose 3–20 letters, digits, underscores or hyphens starting with a letter or digit. Optionally set a future expiry.
3. Copy the link or download an SVG from **QR codes**. Editing the destination keeps the printed code useful. Pause and resume a link, or delete it permanently.
4. Search by destination or code, filter by active, paused or expired status, and page through results. Refresh the dashboard to see counts and seven-day trends.
5. Open **Analytics** for daily clicks over 7, 14 or 30 days. CSV export includes all matching links across pages, with zero-click days included. Dates use UTC. Counts measure redirects, so repeated visits count separately.

## Screenshots

Captured on the live site with a temporary test account. The sample link was deleted after testing.

| Sign in | Mobile links |
| --- | --- |
| <img src="docs/images/login.png" alt="Google and email login" width="600"> | <img src="docs/images/mobile.png" alt="Mobile link controls" width="240"> |

![Daily click report for a test link](docs/images/analytics.png)

## Run locally

Install Docker with Compose and Python. Run these commands from the directory where you want the new checkout.

```sh
git clone https://github.com/varun20102005/urlshortner.git
cd urlshortner
python -c "import secrets; print('JWT_SECRET_KEY='+secrets.token_hex(32)); print('POSTGRES_PASSWORD='+secrets.token_hex(24))" > .env
docker compose up --build --wait
```

Open [localhost:8000/dashboard](http://localhost:8000/dashboard). Compose starts PostgreSQL 17, Redis 7 and the FastAPI container. The container applies migrations before starting Uvicorn. Run `docker compose down` to stop the stack while preserving the database volume. Keep `.env` private and reuse its values on restarts.

### Configuration

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET_KEY` | Private random signing key shared by API instances |
| `POSTGRES_PASSWORD` | Local Compose database password, use random hex |
| `DATABASE_URL` | PostgreSQL connection for the API, supplied by Compose or the host |
| `REDIS_URL` | Redis-compatible connection for caching and rate limits |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime, defaults to 30 minutes |
| `GOOGLE_CLIENT_ID` | Optional public web client ID for a custom origin |

For development without Docker, use Python 3.12, install `pip install -r requirements.txt`, and set `DATABASE_URL`, `REDIS_URL` and `JWT_SECRET_KEY` in the process environment. Run `python -m app.migrate` followed by `uvicorn app.main:app --reload`.

### Google and email authentication

The hosted dashboard uses Google Identity Services. For another deployment, create a Web application client in Google Auth Platform, register the exact JavaScript origin (for example `http://localhost:8000`), and set `GOOGLE_CLIENT_ID` for the API. With Compose, add it to `.env` and recreate the API container. No Google client secret is needed. The built-in public ID is offered only on the vkurl Render hostname.

The API verifies the Google ID token, audience, verified email and browser nonce. It associates accounts by Google subject. Email registration and login validate address syntax in the browser and API. Password registration does not verify mailbox ownership. Passwords are hashed with Argon2. The dashboard keeps the session JWT in local storage and removes it on logout.

## API guide

Use the interactive [OpenAPI documentation](https://vkurl.onrender.com/docs) for schemas. Send `Authorization: Bearer <token>` for account and link management.

| Method and path | Result |
| --- | --- |
| `POST /api/auth/register`, `POST /api/auth/login` | Email account creation and sign-in |
| `GET /api/auth/google/config`, `POST /api/auth/google` | Start Google sign-in and exchange the credential |
| `GET /api/auth/me` | Current account |
| `POST /api/shorten`, `GET /api/urls` | Create and list links |
| `GET`, `PATCH`, `DELETE /api/urls/{code}` | Inspect, edit, pause, resume or remove a link |
| `GET /api/urls/{code}/qr` | SVG QR code |
| `GET /api/analytics/{code}`, `GET /api/analytics/{code}/advanced` | Click summaries and time series |
| `GET /api/export.csv` | Filter by `q`, `state` and `days` |
| `GET /{code}` | Public 302 redirect, 404 for missing or paused links, 410 for expired links |
| `GET /health` | API, database and cache checks |

## Deployment and tests

The live stack uses Render, Neon PostgreSQL and Render Key Value. See [render.yaml](render.yaml) for service definitions. The deployment branch is `codex/linkly-deployment`. Allow extra time for the first request after an idle period.

PostgreSQL checks link state, increments the counter and records the click event in one statement. The API validates cached destinations against PostgreSQL on every redirect. It commits the click before writing to Redis so a slow cache write cannot hold the link's row lock. Redis caches destinations for up to five minutes. Per-IP limits allow five shortening requests per minute and 15 per minute per authentication endpoint. Redis outages can disable rate limiting.

[GitHub Actions](.github/workflows/test.yml) runs pytest, JavaScript syntax checks, the Docker stack and Chromium tests. It also checks PostgreSQL readiness and Redis command activity. Google identity tests simulate token verification so CI needs no personal Google account.

For local tests, install `pip install -r requirements-dev.txt playwright` and `python -m playwright install chromium`. Point `TEST_DATABASE_URL` at a **disposable PostgreSQL database** named `url_shortener_test` before running `python -m pytest -q`. With the local stack running, `python e2e/browser.py` creates a unique account, exercises link management and removes the sample link. Set `LINKLY_SCREENSHOTS` to an existing output directory to capture desktop and mobile views.

### Redirect concurrency checks

With the disposable test database configured as above, run `python -m pytest -q tests/test_api.py -k 'concurrent or cache' --durations=10`. Each concurrent case sends 64 requests through 16 workers to one link, starting with a warm cache, a stale destination or simulated 20 ms cache write timeouts. The tests check every redirect destination, the link counter and the number of click events. They run in-process and never follow the redirects. Separate tests block a cache write and simulate a failed commit to verify transaction ordering without relying on timing thresholds.

[License](LICENSE)
