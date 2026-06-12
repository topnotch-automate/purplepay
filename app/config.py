from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite:///./purplepay.db"
    momo_merchant_number: str = "233XXXXXXXXX"
    momo_merchant_name: str = "PurplePay Store"
    webhook_secret: str = "dev-webhook-secret"
    africastalking_api_key: str = ""
    africastalking_username: str = ""
    admin_password: str = "changeme"
    base_url: str = "http://localhost:8000"
    order_expiry_minutes: int = 45
    download_token_hours: int = 72
    download_max_count: int = 3
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    order_rate_limit: str = "5/hour"
    strict_phone_match: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
