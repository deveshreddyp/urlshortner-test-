# Linkly
Run the FastAPI dashboard backed by PostgreSQL 17 and Redis.

## Local launch
With Docker Desktop running, open PowerShell in this folder. For a new installation only, generate a fresh .env in an empty configuration directory using the following command from the project root.

    python -c "import secrets; print('JWT_SECRET_KEY='+secrets.token_hex(32),'POSTGRES_PASSWORD='+secrets.token_hex(24),sep=chr(10),file=open('.env','x'))"
    docker compose up --build --wait

Open http://127.0.0.1:8000/dashboard and register. Use /docs for API schemas and /health for dependency checks. Stop with docker compose down. The named PostgreSQL volume persists. Keep .env private and retain the password across restarts.

For native development install requirements.txt with Python 3.11 or 3.12. Set DATABASE_URL (postgresql+psycopg), REDIS_URL and JWT_SECRET_KEY in the process environment. Run python -m app.migrate then uvicorn app.main:app. The migration supports fresh databases and the supplied v2 schema with user ownership. Back up existing data before upgrading.

## Link management
POST /api/auth/register with email and password, then POST /api/auth/login with form username (email) and password. Send the returned bearer token on management requests. GET /api/auth/me checks identity.

POST /api/shorten takes url, optional expires_at with timezone and optional alias (3 to 20 characters, alphanumeric first, then letters, digits, hyphens or underscores). Aliases are case sensitive. Conflicts return 409. Creation allows five requests per IP per minute. Registration and login each allow 15 per IP per minute. Limits fail open during Redis outages.

GET /api/urls accepts offset, limit (default 25, maximum 100) and q for case-insensitive literal search across codes and destinations. X-Account-Links and X-Account-Clicks give lifetime totals. X-Matching-Links counts filtered links. GET, PATCH or DELETE /api/urls/{code} reads, changes or removes a link. PATCH accepts url and enabled. Download an SVG from GET /api/urls/{code}/qr. GET /api/analytics/{code} gives totals and /advanced adds daily UTC counts. GET /api/export.csv accepts q and days (7, 14 or 30, default 30). It includes every matching owned code across pages, one row per UTC date through today, including zero clicks. Public GET /{code} redirects with 302, returns 404 for missing or paused codes and 410 after expiry.

## Testing
Use a dedicated disposable PostgreSQL database named url_shortener_test. Set TEST_DATABASE_URL to its psycopg URL. The suite clears its users, links and events. Redis is simulated in memory with Lua enabled.

    pip install -r requirements-dev.txt
    python -m pytest -q
    node --check app/static/script.js

## Release boundaries
The dashboard requests ten links per page. The analytics dropdown shows links on the current page. Search to locate a specific link. Browser tokens remain in local storage. Before public hosting configure TLS, trusted host and proxy handling, secret management, monitoring, backups and restore tests. Check rate limits behind the proxy. Run the CI container smoke check and verify redirects and QR scans using the intended domain.

## Live browser checks
On Windows with Docker Desktop, Python, Chrome and Python Playwright installed, run ./Run-Linkly.ps1 from PowerShell. It generates .env only if missing, starts the linkly Compose project, checks both services and runs e2e/browser.py. The test creates a unique account and deletes its test link on success. Use a development stack. The stack remains running. Stop it with docker compose -p linkly down. Keep .env private.

## Render deployment
Create a free Neon project near Singapore and use the direct PostgreSQL URL with SSL enabled. In Render, select New Blueprint, repository varun20102005/urlshortner and branch codex/linkly-deployment. Enter the direct URL as DATABASE_URL in Render only. The blueprint creates a free Docker web service and a private free Key Value instance. Verify /health and open the root page. The cache is disposable. PostgreSQL holds persistent data. Free plans have quotas and cold starts. Keep independent backups.
