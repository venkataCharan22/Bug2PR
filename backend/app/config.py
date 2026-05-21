"""Application configuration using Pydantic Settings."""

import os
from pathlib import Path
from pydantic_settings import BaseSettings


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Bug2PR"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8001

    # Paths
    UPLOADS_DIR: str = str(BASE_DIR / "uploads")
    CHROMA_DB_DIR: str = str(BASE_DIR / "chroma_db")
    DATABASE_PATH: str = str(BASE_DIR / "projects.db")

    # LLM - Ollama (local, fast with gemma3)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "gemma3"

    # LLM - IBM Bob CLI (PRIMARY for IBM Bob Hackathon)
    # Bob CLI is invoked via subprocess; install with `npm install -g bobshell`.
    BOBSHELL_API_KEY: str = ""
    BOB_CLI_PATH: str = "bob"
    BOB_TIMEOUT_SECONDS: int = 90

    # LLM - Google Gemini (online, works without local setup)
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # LLM - Groq (cloud fallback, very fast - free tier)
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # Embeddings
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # GitHub Integration (Bug2PR auto-PR feature)
    GITHUB_TOKEN: str = ""
    GITHUB_DEFAULT_OWNER: str = ""
    GITHUB_DEFAULT_REPO: str = ""

    # Slack Integration
    SLACK_WEBHOOK_URL: str = ""
    SLACK_CHANNEL: str = "#engineering"

    # Sentry Integration (optional)
    SENTRY_WEBHOOK_SECRET: str = ""

    # Environment
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # CORS (legacy list form, kept for compatibility)
    ALLOWED_ORIGINS: list = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]

    # File Upload
    MAX_UPLOAD_SIZE_MB: int = 100

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()

# Ensure required directories exist
os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
os.makedirs(settings.CHROMA_DB_DIR, exist_ok=True)
