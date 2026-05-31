"""Application configuration via environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    api_env: str = "development"
    api_log_level: str = "info"
    api_secret_key: str = "change-me"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ultrabase"

    # Auth
    jwt_secret: str = "change-me"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
