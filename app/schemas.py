from datetime import datetime, timezone

from pydantic import BaseModel, HttpUrl, field_validator


from email_validator import EmailNotValidError, validate_email


def normalize_email(value: str) -> str:
    try:
        result = validate_email(value.strip().lower(), check_deliverability=False, allow_smtputf8=False)
    except EmailNotValidError:
        raise ValueError("Enter a valid email address, such as name@example.com.") from None
    return result.normalized


class UserCreate(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):

        if len(value) < 8:
            raise ValueError(
                "Password must be at least 8 characters"
            )

        return value


class UserResponse(BaseModel):
    id: int
    email: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


from pydantic import Field

class URLCreate(BaseModel):
    alias: str | None = Field(None, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{2,19}$")
    url: HttpUrl
    expires_at: datetime | None = None

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):

        if value.scheme not in ("http", "https"):
            raise ValueError(
                "Only HTTP and HTTPS are allowed"
            )

        if value.username or value.password:
            raise ValueError(
                "URLs containing credentials are not allowed"
            )

        return value

    @field_validator("expires_at")
    @classmethod
    def validate_expiration(cls, value):

        if value is not None:

            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(
                    "Expiration must include a timezone"
                )

            value = value.astimezone(timezone.utc)

            if value <= datetime.now(timezone.utc):
                raise ValueError(
                    "Expiration must be in the future"
                )

        return value


class URLResponse(BaseModel):
    short_code: str
    short_url: str


class URLDetailResponse(BaseModel):
    short_code: str
    original_url: str
    created_at: datetime


class URLDashboardItem(BaseModel):
    week: list[int]
    enabled: bool
    short_code: str
    original_url: str
    total_clicks: int
    created_at: datetime
    expires_at: datetime | None = None


class URLAnalyticsResponse(BaseModel):
    short_code: str
    original_url: str
    total_clicks: int
    created_at: datetime


class DailyClickItem(BaseModel):
    date: str
    clicks: int


class AdvancedAnalyticsResponse(BaseModel):
    short_code: str
    original_url: str
    total_clicks: int
    created_at: datetime
    expires_at: datetime | None
    daily_clicks: list[DailyClickItem]