"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized ChurnIQ configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Retenlyx"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "dev-insecure-secret-key-change-in-production-32chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./churniq_dev.db"
    SYNC_DATABASE_URL: str = "sqlite:///./churniq_dev.db"

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # MLflow & Storage
    MLFLOW_TRACKING_URI: str = "file:./ml/experiments"
    ARTIFACT_STORAGE_PATH: str = "./ml/artifacts"
    DATASET_STORAGE_PATH: str = "./ml/datasets"
    MAX_UPLOAD_SIZE_MB: int = 50

    # Risk & MLOps Defaults
    DEFAULT_CHURN_THRESHOLD: float = 0.50
    HIGH_RISK_THRESHOLD: float = 0.70
    MEDIUM_RISK_THRESHOLD: float = 0.40
    MIN_RETRAINING_SAMPLES: int = 200

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def _clean_origins(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origins(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def artifact_dir(self) -> Path:
        """Ensure and return artifact storage directory."""
        path = Path(self.ARTIFACT_STORAGE_PATH)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def dataset_dir(self) -> Path:
        """Ensure and return dataset storage directory."""
        path = Path(self.DATASET_STORAGE_PATH)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
