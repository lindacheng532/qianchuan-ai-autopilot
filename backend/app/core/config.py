from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Qianchuan AI AutoPilot"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "mysql+pymysql://autopilot:autopilot_dev_password@mysql:3306/qianchuan_autopilot"
    redis_url: str = "redis://redis:6379/0"
    cors_origins: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
