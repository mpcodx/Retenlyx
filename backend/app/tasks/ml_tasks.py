"""Background ML, bulk prediction, drift monitoring, and gated retraining tasks."""

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import desc, select

from app.core.config import settings
from app.core.database import SyncSessionLocal
from app.core.logging import get_logger
from app.ml.ingestion.loader import load_csv_dataset
from app.ml.monitoring.drift import detect_data_drift
from app.ml.training.trainer import train_and_compare_models
from app.ml.validation.validator import validate_churn_dataset
from app.models.dataset import DatasetVersion
from app.models.ml import ModelVersion, TrainingRun
from app.models.prediction import Prediction
from app.models.tenant import Organization
from app.tasks.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(name="app.tasks.ml_tasks.run_scheduled_drift_checks")
def run_scheduled_drift_checks() -> dict:
    """Periodic drift check across active organizations with Production models."""
    checked = 0
    drifted_orgs = []
    with SyncSessionLocal() as db:
        orgs = db.execute(select(Organization).where(Organization.deleted_at.is_(None))).scalars().all()
        for org in orgs:
            mv = db.execute(
                select(ModelVersion)
                .where(ModelVersion.organization_id == org.id, ModelVersion.stage == "Production")
                .order_by(desc(ModelVersion.created_at))
            ).scalars().first()
            if not mv or not mv.baseline_stats:
                continue
            rows = [
                r
                for r in db.execute(
                    select(Prediction.input_features)
                    .where(Prediction.organization_id == org.id)
                    .order_by(desc(Prediction.created_at))
                    .limit(500)
                )
                .scalars()
                .all()
                if isinstance(r, dict) and r
            ]
            if len(rows) < 20:
                continue
            checked += 1
            report = detect_data_drift(mv.baseline_stats, pd.DataFrame(rows))
            if report["status"] == "drift_detected":
                drifted_orgs.append(str(org.id))
                logger.warning("Data drift detected for org %s: %s", org.id, report["drifted_features"])

    return {"status": "completed", "checked_organizations": checked, "drifted_orgs": drifted_orgs}


@celery_app.task(name="app.tasks.ml_tasks.run_scheduled_retraining_checks")
def run_scheduled_retraining_checks() -> dict:
    """Gated retraining check: requires minimum sample size & validation; never auto-promotes."""
    triggered = 0
    with SyncSessionLocal() as db:
        orgs = db.execute(select(Organization).where(Organization.deleted_at.is_(None))).scalars().all()
        for org in orgs:
            dv = db.execute(
                select(DatasetVersion)
                .where(
                    DatasetVersion.organization_id == org.id,
                    DatasetVersion.validation_status.in_(["passed", "warning"]),
                )
                .order_by(desc(DatasetVersion.created_at))
            ).scalars().first()
            if not dv or dv.row_count < settings.MIN_RETRAINING_SAMPLES:
                continue

            df, _ = load_csv_dataset(Path(dv.file_path))
            val = validate_churn_dataset(df, require_target=True)
            if val["status"] == "failed":
                continue

            run = TrainingRun(
                organization_id=org.id,
                dataset_version_id=dv.id,
                trigger_type="scheduled",
                status="running",
                random_seed=42,
                started_at=datetime.now(timezone.utc),
            )
            db.add(run)
            db.flush()

            try:
                result = train_and_compare_models(
                    df=df,
                    organization_id=str(org.id),
                    dataset_version_id=str(dv.id),
                    random_seed=42,
                )
                run.status = "completed"
                run.completed_at = datetime.now(timezone.utc)
                for idx, m in enumerate(result["models"]):
                    db.add(
                        ModelVersion(
                            organization_id=org.id,
                            training_run_id=run.id,
                            dataset_version_id=dv.id,
                            name=f"churn-{m['algorithm']}",
                            algorithm=m["algorithm"],
                            version=f"sched-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}-{idx+1}",
                            stage="Candidate" if idx == 0 else "Development",
                            approval_status="pending",
                            artifact_path=m["artifact_path"],
                            optimal_threshold=m["optimal_threshold"],
                            hyperparameters=m["hyperparameters"],
                            metrics=m["metrics"],
                            feature_importance=m["feature_importance"],
                            baseline_stats=m["baseline_stats"],
                        )
                    )
                triggered += 1
            except Exception as exc:
                run.status = "failed"
                run.error_message = str(exc)
                run.completed_at = datetime.now(timezone.utc)
            db.commit()

    return {"status": "completed", "retrained_organizations": triggered}
