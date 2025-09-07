from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    RATE_LIMITING_ENABLE: bool = False
    RATE_LIMITING_FREQUENCY: str = "2/minute"
    RATE_LIMITING_MIN_DELAY: float = 2.0
    RATE_LIMITING_MAX_DELAY: float = 5.0
    DATA_SAVING_ENABLE: bool = True
    DATA_SAVING_PATH: str = "data"
    DATA_SAVING_FORMAT: str = "json"


settings = Settings()
