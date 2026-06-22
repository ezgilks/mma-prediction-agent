from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Anthropic — can be omitted when MOCK_AGENT=true
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"
    anthropic_max_tokens: int = 4096

    # Database
    database_url: str = "sqlite+aiosqlite:///./mma_agent.db"

    # Scraper
    scraper_timeout_seconds: int = 15
    scraper_stale_after_hours: int = 24   # re-scrape a fighter if data is older than this

    # CORS — comma-separated list of allowed origins
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Set to true to skip the Anthropic API and return a hardcoded prediction.
    mock_agent: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
