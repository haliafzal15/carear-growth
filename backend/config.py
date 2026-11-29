from pydantic_settings import BaseSettings, SettingsConfigDict


class HardCodedSettings:
    default_currency = "USD"
    default_language = "en"
    default_timezone = "UTC"


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Password reset flow
    reset_token_expire_minutes: int = 30
    frontend_reset_url: str = "http://localhost:8000/html/login2.html"

    # SMTP (used to email password reset links)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "no-reply@careergrowth.local"
    smtp_use_tls: bool = True

    # Gemini AI Studio
    gemini_ai_studio_key: str = ""
    gemini_model: str = "gemini-3.6-flash"
    gemini_fallback_models: str = "gemini-3-flash-preview,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-flash-lite-latest"
    gemini_timeout_seconds: float = 60.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
