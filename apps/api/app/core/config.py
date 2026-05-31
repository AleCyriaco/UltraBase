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

    # RAG — Embedding
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str = ""
    embedding_dim: int = 1536

    # RAG — Chunking
    chunk_size: int = 512
    chunk_overlap: int = 50

    # LLM — Chat
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.7

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
