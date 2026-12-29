from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "FocusLab 静思实验室"
    database_url: str = "sqlite+aiosqlite:///./focuslab.db"
    parent_pin: str = "1234"
    cors_origins: str = "*"

    # OpenAI-compatible AI service defaults (can also be configured in Parent Dashboard)
    ai_enabled: bool = False
    ai_provider_name: str = "OpenAI 兼容服务"
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_temperature: float = 0.7
    ai_timeout_seconds: int = 60
    ai_max_tokens: int = 2800

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
