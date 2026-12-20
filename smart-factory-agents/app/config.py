"""Application settings loaded from environment and an optional .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    nvidia_api_key: str | None = None
    llm_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    embed_model: str = "nvidia/nemotron-3.5-embed-1b"
    mock_mode: bool = False
    tick_interval_seconds: float = 1.0
    memory_window: int = 50
    anomaly_cooldown_seconds: float = 4.0
    llm_retries: int = 2
    rag_top_k: int = 3
    twin_path: str = "twin/factory.usda"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def nim_enabled(self) -> bool:
        return bool(self.nvidia_api_key) and not self.mock_mode


settings = Settings()
