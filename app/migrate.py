"""Bootstrap or upgrade the Linkly v2 schema on PostgreSQL."""
from sqlalchemy import text
from app.database import engine, Base
from app import models

with engine.begin() as conn:
    conn.execute(text("SELECT pg_advisory_xact_lock(2385611)"))
    Base.metadata.create_all(conn)
    conn.execute(text("ALTER TABLE urls ADD COLUMN IF NOT EXISTS enabled BOOLEAN NOT NULL DEFAULT TRUE"))

    conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub VARCHAR(255)"))
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_google_sub ON users(google_sub)"))
    conn.execute(text("ALTER TABLE users ALTER COLUMN hashed_password DROP NOT NULL"))
