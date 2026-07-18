from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Veloq AI API"
    environment: str = "development"
    database_url: str = ""
    openai_api_key: str = ""
    ai_provider: str = "openai"
    ai_model: str = Field(default="gpt-5", validation_alias="OPENAI_MODEL")
    ai_fallback_answer: str = "I’m unable to reach the AI provider right now, so I’m returning a safe fallback response."
    ai_fallback_summary: str = "Fallback reasoning was used because the provider call failed."
    ai_fallback_query: str = "current request"
    memory_importance_threshold: int = 50


settings = Settings()
