from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App Environment & Version
    ENVIRONMENT: Literal["development", "production", "test"] = "development"
    LOG_LEVEL: str = "INFO"
    CORPUS_VERSION: str = "v1.0-pilot"
    APP_PORT: int = 8000
    FRONTEND_PORT: int = 5173

    # PostgreSQL + pgvector
    POSTGRES_USER: str = "regintel"
    POSTGRES_PASSWORD: str = "regintel_secret"
    POSTGRES_DB: str = "regintel_db"
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://regintel:regintel_secret@localhost:5432/regintel_db",
        description="Async database connection string for FastAPI application",
    )
    DATABASE_SYNC_URL: str = Field(
        default="postgresql+psycopg2://regintel:regintel_secret@localhost:5432/regintel_db",
        description="Sync database connection string for Alembic migrations",
    )

    # Redis & Celery
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Neo4j Graph Database
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "regintel_neo4j_password"

    # Object / File Storage
    STORAGE_PATH: str = "./data/storage"

    # M1.2 Parsing & OCR
    OCR_CONFIDENCE_THRESHOLD: float = 70.0
    MAX_TABLE_ROWS_PER_SPLIT: int = 25
    INGESTION_CONCURRENCY: int = 1
    TESSERACT_CMD: str | None = None

    # External APIs
    GEMINI_API_KEY: str = ""

    # Authentication (users, JWT, refresh cookie). Secrets come from the environment only.
    JWT_SECRET: str = ""  # required outside development (at least 32 bytes)
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 7
    REFRESH_REUSE_GRACE_SECONDS: int = 10
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 10
    # Pepper for one-time codes and for hashing client IPs in auth logs
    OTP_PEPPER: str = ""
    # Comma-separated origins allowed by CORS (never "*")
    CORS_ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Secure refresh cookie: None means automatic (off on localhost/development only)
    AUTH_COOKIE_SECURE: bool | None = None
    # Admin bootstrap for scripts/seed_users.py
    SEED_ADMIN_EMAIL: str = ""
    SEED_ADMIN_PASSWORD: str = ""
    # Per-window request limits (fixed 60-second or 1-hour windows, stored in the database)
    RATE_LOGIN_PER_IP_PER_MIN: int = 20
    RATE_REGISTER_PER_IP_PER_HOUR: int = 10
    RATE_AI_PER_USER_PER_HOUR: int = 60
    RATE_AI_PER_IP_PER_HOUR: int = 120
    # All AI requests from all users together, per hour (protects the LLM budget)
    AI_GLOBAL_PER_HOUR: int = 1000
    # Admin routes re-check the account's role and status in the database on every request
    ADMIN_LIVE_ROLE_CHECK: bool = True
    DEBRIEF_PER_USER_PER_HOUR: int = 10

    # Email codes (sign-up verification, password reset)
    OTP_TTL_MINUTES: int = 10
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_SENDS_PER_EMAIL_PER_HOUR: int = 5
    OTP_SENDS_PER_IP_PER_HOUR: int = 20
    RESET_TOKEN_MINUTES: int = 10

    # Outgoing email: "console" (development only), "smtp", or "memory" (tests).
    # Empty means console in development and smtp everywhere else.
    EMAIL_BACKEND: str = ""
    # Folder for EMAIL_BACKEND=file (development and test only; used by browser tests)
    EMAIL_FILE_DIR: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_STARTTLS: bool = True
    MAIL_FROM: str = ""

    # M2 Market Data Provider Settings
    BROKER_PROVIDER: str = "angel"
    ANGEL_API_KEY: str = "1Rbtf4bX"
    ANGEL_CLIENT_CODE: str = ""
    ANGEL_PIN: str = ""
    ANGEL_TOTP_SECRET: str = ""
    MARKET_DATA_FALLBACK: str = "yfinance"
    # Daily EOD refresh scheduler inside the API process (off by default: no live calls unless enabled)
    PRICE_REFRESH_ENABLED: bool = False

    # M2.4 LLM Summary Settings
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    LLM_PRIMARY: str = "groq"
    LLM_FALLBACK: str = "gemini"
    GEMINI_MODEL: str = "gemini-1.5-flash"
    GROQ_DAILY_REQUEST_CAP: int = 1000
    GROQ_DAILY_TOKEN_CAP: int = 500000
    SUMMARY_PER_USER_PER_HOUR: int = 30
    SUMMARY_CACHE_TTL_SECONDS: int = 3600

    # M3 Financial Terms & Learning Settings
    M3_LLM_PARAPHRASE_ENABLED: bool = True
    CHAT_PER_USER_PER_HOUR: int = 60

    # M4 Virtual Portfolio Settings (DEC-016)
    DEFAULT_STARTING_BALANCE: float = 1000000.0  # ₹10 Lakhs virtual initial capital
    SIMULATION_FEE_PCT: float = 0.001            # 0.10% brokerage/turnover fee per trade
    SIMULATION_FEE_FLAT: float = 20.0            # ₹20 flat execution fee per trade
    BASE_CURRENCY: str = "INR"

    # M4.10 Optional Extras Feature Flags
    FEATURE_PRACTICE_GOALS: bool = True
    FEATURE_HINDSIGHT_STRESS: bool = True
    FEATURE_TEACHER_EXPORT: bool = True

    @model_validator(mode="after")
    def resolve_sqlite_path(self) -> "Settings":
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        canonical_db = repo_root / "data" / "regintel.db"
        if canonical_db.exists():
            clean_path = str(canonical_db).replace("\\", "/")
            if "sqlite" in self.DATABASE_URL and "./data/regintel.db" in self.DATABASE_URL:
                self.DATABASE_URL = f"sqlite+aiosqlite:///{clean_path}"
            if "sqlite" in self.DATABASE_SYNC_URL and "./data/regintel.db" in self.DATABASE_SYNC_URL:
                self.DATABASE_SYNC_URL = f"sqlite:///{clean_path}"
        return self


@lru_cache
def get_settings() -> Settings:
    """Returns cached application settings instance."""
    return Settings()
