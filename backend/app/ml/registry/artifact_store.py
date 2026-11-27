"""Artifact storage abstraction keeping ML binaries outside PostgreSQL."""

from pathlib import Path
from typing import Any

import joblib

from app.core.config import settings


class LocalArtifactStore:
    """Stores and loads serialized ML pipelines and SHAP background data on disk."""

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir or settings.artifact_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save_bundle(self, org_id: str, model_id: str, bundle: Any) -> str:
        """Persist a model bundle and return its relative storage key."""
        org_dir = self.base_dir / str(org_id)
        org_dir.mkdir(parents=True, exist_ok=True)
        target = org_dir / f"{model_id}.joblib"
        joblib.dump(bundle, target, compress=3)
        return str(target)

    def load_bundle(self, artifact_path: str) -> Any:
        """Load a serialized model bundle from disk."""
        path = Path(artifact_path)
        if not path.exists():
            raise FileNotFoundError(f"Model artifact not found at {artifact_path}")
        return joblib.load(path)
