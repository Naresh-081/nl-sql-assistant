from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Reads all config from environment variables (or .env file)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # OpenAI
    openai_api_key: str
    llm_model: str = "gpt-4o"
    embedding_model: str = "text-embedding-3-small"

    # Snowflake
    snowflake_account: str
    snowflake_user: str
    snowflake_password: str
    snowflake_database: str
    snowflake_schema: str
    snowflake_warehouse: str
    snowflake_role: str = "PUBLIC"

    # App
    faiss_index_path: str = "./faiss_index"
    max_query_rows: int = 1000
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Cached singleton — reads .env once for the lifetime of the process."""
    return Settings()
