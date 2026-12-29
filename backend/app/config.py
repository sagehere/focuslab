from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "FocusLab 静思实验室"
    database_url: str = "sqlite+aiosqlite:///./focuslab.db"
    parent_pin: str = "1234"
    cors_origins: str = "*"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
