"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven configuration. Loads from env and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = ""
    webhook_secret: str = ""
    database_url: str = "postgresql+asyncpg://localhost/zerde_bot"
    webhook_base_url: str = "https://example.com"
    default_lang: str = "kk"

    @property
    def bot_token_set(self) -> bool:
        """True if BOT_TOKEN is non-empty."""
        return bool(self.bot_token.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings (single instance)."""
    return Settings()
