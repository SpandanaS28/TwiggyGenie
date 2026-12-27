from pathlib import Path

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    DATABASE_URL: str = "sqlite:///./twiggy.db"

    JWT_SECRET: str

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    GROQ_API_KEY: str = ""

    GROQ_MODEL: str = "openai/gpt-oss-20b"

    MCP_INTERNAL_URL: str = "http://127.0.0.1:8000/mcp"

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore"
    )


settings = Settings()