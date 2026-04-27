from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Core service settings
    DEBUG: bool = False
    PROJECT_NAME: str = "AI Knowledge Operations System"

    # Database
    DATABASE_URL: str

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Chroma
    CHROMA_URL: str = "http://localhost:8000"

    # OpenAI / HuggingFace
    OPENAI_API_KEY: str = ""
    HF_TOKEN: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
