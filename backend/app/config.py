from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VaultRAG"
    app_version: str = "1.0.0"

    database_url: str = (
        "postgresql+asyncpg://vaultrag:vaultrag_local_dev_password@localhost:5432/vaultrag"
    )

    secret_key: str = "dev-local-vaultrag-secret-key-change-in-production-0123456789"
    session_cookie_name: str = "vaultrag_session"
    session_expire_minutes: int = 720
    cookie_secure: bool = False

    demo_mode: bool = True
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    rate_limit_enabled: bool = True
    auth_rate_limit_per_min: int = 30
    query_rate_limit_per_min: int = 60

    embedding_dim: int = 384
    max_upload_size_mb: int = 15

    # Optional external LLM provider API keys
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
