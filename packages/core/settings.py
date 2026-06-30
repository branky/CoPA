from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://portfolio:portfolio@localhost:5432/portfolio_agent"
    openai_api_key: str = ""
    plaid_client_id: str = ""
    plaid_secret: str = ""
    plaid_env: str = "sandbox"
    sync_interval_minutes: int = 60
    drift_threshold_pct: float = 5.0
    concentration_threshold_pct: float = 15.0
    cash_drag_threshold_pct: float = 10.0
    config_dir: str = "config"


settings = Settings()
