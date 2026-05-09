from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables (JOB_TRACKER_* prefix)."""

    app_name: str = "Job Application Tracker"
    default_page_size: int = 20
    feature_preview: bool = False
    database_url: str = "sqlite:///./data/applications.db"

    # EX3 – security (Session 11)
    jwt_secret: str = "change-me-before-any-real-deployment-please"
    jwt_issuer: str = "job-tracker"
    jwt_audience: str = "job-tracker-clients"
    jwt_expiry_minutes: int = 30

    # EX3 – Redis / rate limiting (Session 10)
    redis_url: str = "redis://localhost:6379/0"
    rate_limit_per_minute: int = 60

    # EX3 – async refresh worker (Session 09)
    api_base_url: str = "http://localhost:8000"
    refresh_max_concurrency: int = 4

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="JOB_TRACKER_",
        extra="ignore",
    )
