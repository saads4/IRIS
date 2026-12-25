"""Application settings, loaded from environment variables and `.env`."""
from typing import Annotated, List

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    # LLM providers (all optional; tried in this order)
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3-8b-instruct:free"

    # Angel One SmartAPI (data for NSE/BSE)
    angelone_api_key: str = ""
    angelone_client_id: str = ""
    angelone_password: str = ""
    angelone_totp_secret: str = ""         # base32 secret from authenticator app

    # Alpaca paper-trading account (optional, used by the Automator)
    alpaca_api_key: str = ""
    alpaca_secret_key: str = ""

    # How often active deployments are re-evaluated. 0 disables the scheduler.
    automation_sync_minutes: int = 30

    # Server
    port: int = 8000
    log_level: str = "INFO"
    # Comma-separated in the environment, e.g. CORS_ORIGINS=http://a,http://b
    cors_origins: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Database
    db_url: str = "sqlite:///./iris.db"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            return [o.strip().strip('"') for o in value.strip("[] ").split(",") if o.strip()]
        return value


settings = Settings()
