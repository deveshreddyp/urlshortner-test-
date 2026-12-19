from app.database import engine
from app.models import URL, ClickEvent

ClickEvent.__table__.create(
    bind=engine,
    checkfirst=True
)

print("Click events table initialized.")