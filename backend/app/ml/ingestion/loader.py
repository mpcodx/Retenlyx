"""CSV and PostgreSQL data ingestion utilities with hashing and size validation."""

import hashlib
from pathlib import Path
from typing import Tuple

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.core.config import settings
from app.ml.ingestion.cleaner import read_and_clean_raw_csv


def compute_file_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a dataset file."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def load_csv_dataset(file_path: Path) -> Tuple[pd.DataFrame, str]:
    """Load a CSV dataset safely with size checks and encoding fallback."""
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_path.stat().st_size > max_bytes:
        raise ValueError(
            f"Dataset exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB"
        )

    raw_bytes = file_path.read_bytes()
    df, _ = read_and_clean_raw_csv(raw_bytes)
    return df, compute_file_sha256(file_path)


def load_postgres_dataset(
    engine: Engine, table_name: str, organization_id: str
) -> pd.DataFrame:
    """Ingest tenant-scoped customer records from PostgreSQL."""
    # Validate identifier to prevent SQL injection
    if not table_name.replace("_", "").isalnum():
        raise ValueError("Invalid table name")
    query = text(
        f"SELECT * FROM {table_name} WHERE organization_id = :org_id AND deleted_at IS NULL"
    )
    with engine.connect() as conn:
        return pd.read_sql_query(query, conn, params={"org_id": organization_id})
