from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    # ── OpenAI ──────────────────────────────────────────────────────────────
    openai_api_key: str
    openai_model: str = "gpt-4o"

    # ── Twilio ───────────────────────────────────────────────────────────────
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_whatsapp_number: str  # e.g. "whatsapp:+14155238886"

    # ── Database ─────────────────────────────────────────────────────────────
    # SQLite (default): sqlite+aiosqlite:///./carl.db
    # PostgreSQL:       postgresql+asyncpg://user:pass@host/dbname
    database_url: str = "sqlite+aiosqlite:///./carl.db"

    # ── App ───────────────────────────────────────────────────────────────────
    app_env: str = "development"
    log_level: str = "INFO"

    # ── AI Behaviour ──────────────────────────────────────────────────────────
    # How many messages (user + assistant combined) to keep as context window
    max_conversation_history: int = 20
    # Hard cap on response characters (WhatsApp-friendly)
    max_response_length: int = 1500

    # ── Security ─────────────────────────────────────────────────────────────
    # Validate X-Twilio-Signature in production
    validate_twilio_signature: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
