from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables (JOB_TRACKER_* prefix)."""

    app_name: str = "Job Application Tracker"
    default_page_size: int = 20
    feature_preview: bool = False
    database_url: str = "sqlite:///./data/applications.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="JOB_TRACKER_",
        extra="ignore",
    )
