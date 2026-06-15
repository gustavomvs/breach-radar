from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://breach:breach@localhost:5432/breach_radar"
    hibp_feed_url: str = "https://haveibeenpwned.com/api/v3/breaches"
    hibp_user_agent: str = "Breach-Radar-Challenge"
    request_timeout: float = 30.0

    scheduler_enabled: bool = True
    sync_interval_minutes: int = 60
    sync_on_startup: bool = True


settings = Settings()
