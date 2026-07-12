from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    database_url: str = "postgresql+asyncpg://mininotebook:mininotebook@localhost:5432/mininotebook"
    database_url_sync: str = "postgresql://mininotebook:mininotebook@localhost:5432/mininotebook"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "mininotebook"
    s3_region: str = "us-east-1"
    jwt_secret: str = "change-me"
    frontend_url: str = "http://localhost:3000"
    max_sources_per_notebook: int = 50
    max_words_per_notebook: int = 500000
    max_file_size_mb: int = 50
    context_token_budget: int = 100000
    openai_chat_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"


settings = Settings()


def is_openai_configured() -> bool:
    key = settings.openai_api_key.strip()
    if not key:
        return False
    if key.startswith("sk-your"):
        return False
    if key in {"sk-", "your-api-key", "changeme"}:
        return False
    return True
