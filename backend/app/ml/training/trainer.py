"""Reproducible multi-model training, hyperparameter tuning, and MLflow tracking."""

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import mlflow
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from app.core.config import settings
from app.core.logging import get_logger
from app.ml.evaluation.metrics import evaluate_binary_classifier, find_optimal_threshold
from app.ml.features.engineer import ChurnFeatureEngineer
from app.ml.preprocessing.pipeline import build_preprocessor, infer_feature_columns
from app.ml.registry.artifact_store import LocalArtifactStore
from app.ml.validation.validator import normalize_dataframe_columns

logger = get_logger(__name__)


def _extract_target(df: pd.DataFrame) -> np.ndarray:
    """Convert Churn column to binary 0/1 numpy array."""
    return (
        df["Churn"]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin(["yes", "1", "true"])
        .astype(int)
        .to_numpy()
    )


def _compute_baseline_stats(df_features: pd.DataFrame) -> Dict[str, Any]:
    """Compute reference feature distributions on training data for drift monitoring."""
    stats: Dict[str, Any] = {"numeric": {}, "categorical": {}}
    for col in df_features.select_dtypes(include=["number"]).columns:
        s = df_features[col].dropna()
        if len(s) > 0:
            hist, edges = np.histogram(s, bins=10)
            stats["numeric"][col] = {
                "mean": round(float(s.mean()), 4),
                "std": round(float(s.std(ddof=0)), 4),
                "min": round(float(s.min()), 4),
                "max": round(float(s.max()), 4),
                "hist_counts": [int(x) for x in hist],
                "hist_edges": [round(float(x), 4) for x in edges],
            }
    for col in df_features.select_dtypes(include=["object", "category"]).columns:
        vc = df_features[col].fillna("Missing").astype(str).value_counts(normalize=True)
        stats["categorical"][col] = {str(k): round(float(v), 4) for k, v in vc.head(20).items()}
    return stats


def _extract_global_feature_importance(pipeline: Pipeline, algorithm: str) -> Dict[str, float]:
    """Extract normalized global feature importance from fitted pipeline."""
    preprocessor = pipeline.named_steps["preprocessor"]
    estimator = pipeline.named_steps["classifier"]

    try:
        feature_names = list(preprocessor.get_feature_names_out())
    except Exception:
        feature_names = []

    if hasattr(estimator, "feature_importances_"):
        importances = np.asarray(estimator.feature_importances_, dtype=float)
    elif hasattr(estimator, "coef_"):
        importances = np.abs(np.asarray(estimator.coef_[0], dtype=float))
    else:
        return {}

    total = float(importances.sum()) or 1.0
    normalized = importances / total
    pairs = [
        (name.replace("num__", "").replace("cat__", ""), round(float(val), 4))
        for name, val in zip(feature_names, normalized)
    ]
    pairs.sort(key=lambda x: x[1], reverse=True)
    return dict(pairs[:25])


def _derive_unsupervised_risk_labels(df: pd.DataFrame, seed: int = 42) -> np.ndarray:
    """Use Scikit-learn KMeans clustering to derive binary risk clusters on unlabeled data."""
    engineer = ChurnFeatureEngineer()
    eng_df = engineer.transform(df)
    num_cols, cat_cols = infer_feature_columns(eng_df)
    prep = build_preprocessor(num_cols, cat_cols)
    X_proc = prep.fit_transform(eng_df)

    km = KMeans(n_clusters=2, random_state=seed, n_init=10)
    clusters = km.fit_predict(X_proc)

    # Identify which cluster represents higher churn risk (higher charges / lower tenure / MTM)
    scores = {}
    for c_id in (0, 1):
        mask = clusters == c_id
        sub = eng_df[mask]
        risk_score = 0.0
        if "is_month_to_month" in sub.columns:
            risk_score += float(sub["is_month_to_month"].mean()) * 2.0
        if "MonthlyCharges" in sub.columns and sub["MonthlyCharges"].notna().any():
            risk_score += float(sub["MonthlyCharges"].mean()) / 100.0
        if "tenure" in sub.columns and sub["tenure"].notna().any():
            risk_score -= float(sub["tenure"].mean()) / 50.0
        scores[c_id] = risk_score

    high_risk_cluster = 1 if scores[1] >= scores[0] else 0
    return (clusters == high_risk_cluster).astype(int)


def train_and_compare_models(
    df: pd.DataFrame,
    organization_id: str,
    dataset_version_id: str,
    algorithms: Optional[List[str]] = None,
    random_seed: int = 42,
    cv_folds: int = 3,
    custom_params: Optional[Dict[str, Any]] = None,
    artifact_store: Optional[LocalArtifactStore] = None,
    mlflow_tracking_uri: Optional[str] = None,
) -> Dict[str, Any]:
    """Train Logistic Regression, Random Forest, and XGBoost on stratified splits.

    Returns comparison results, metrics, optimal thresholds, and artifact paths.
    """
    norm_df = normalize_dataframe_columns(df)
    label_source = "observed_target"
    if "Churn" in norm_df.columns and norm_df["Churn"].dropna().nunique() >= 2:
        norm_df = norm_df.dropna(subset=["Churn"]).reset_index(drop=True)
        y = _extract_target(norm_df)
    else:
        if len(norm_df) < 20:
            raise ValueError("Unlabeled training dataset must contain at least 20 rows.")
        label_source = "unsupervised_kmeans_clustering"
        y = _derive_unsupervised_risk_labels(norm_df, seed=random_seed)

    if len(np.unique(y)) < 2:
        raise ValueError("Dataset could not be separated into two classes for training.")

    selected_algos = algorithms or ["logistic_regression", "random_forest", "xgboost"]
    store = artifact_store or LocalArtifactStore()

    # Stratified 70 / 15 / 15 split
    idx_all = np.arange(len(norm_df))
    idx_train, idx_temp, y_train, y_temp = train_test_split(
        idx_all, y, test_size=0.30, stratify=y, random_state=random_seed
    )
    idx_val, idx_test, y_val, y_test = train_test_split(
        idx_temp, y_temp, test_size=0.50, stratify=y_temp, random_state=random_seed
    )

    df_train = norm_df.iloc[idx_train].reset_index(drop=True)
    df_val = norm_df.iloc[idx_val].reset_index(drop=True)
    df_test = norm_df.iloc[idx_test].reset_index(drop=True)

    # Infer schema strictly from training data
    engineer = ChurnFeatureEngineer()
    train_engineered = engineer.transform(df_train)
    numeric_cols, categorical_cols = infer_feature_columns(train_engineered)
    baseline_stats = _compute_baseline_stats(train_engineered)

    pos_count = int((y_train == 1).sum())
    neg_count = int((y_train == 0).sum())
    scale_pos_weight = round(neg_count / max(pos_count, 1), 4)

    # Configure MLflow safely
    tracking_uri = mlflow_tracking_uri or settings.MLFLOW_TRACKING_URI
    mlflow_experiment_id = None
    mlflow_enabled = True
    try:
        mlflow.set_tracking_uri(tracking_uri)
        exp_name = f"churniq_org_{organization_id}"
        exp = mlflow.get_experiment_by_name(exp_name)
        mlflow_experiment_id = exp.experiment_id if exp else mlflow.create_experiment(exp_name)
    except Exception as exc:
        logger.warning("MLflow unavailable (%s); continuing with local artifact tracking.", exc)
        mlflow_enabled = False

    cp = custom_params or {}
    lr_c = float(cp.get("C", 1.0))
    rf_estimators = int(cp.get("n_estimators", 150))
    rf_depth = int(cp.get("max_depth", 10))
    xgb_estimators = int(cp.get("n_estimators", 150))
    xgb_depth = int(cp.get("max_depth", 4))
    xgb_lr = float(cp.get("learning_rate", 0.08))

    candidates = {
        "logistic_regression": {
            "estimator": LogisticRegression(
                C=lr_c,
                class_weight="balanced",
                max_iter=1000,
                random_state=random_seed,
            ),
            "params": {"C": lr_c, "class_weight": "balanced", "max_iter": 1000},
        },
        "random_forest": {
            "estimator": RandomForestClassifier(
                n_estimators=rf_estimators,
                max_depth=rf_depth,
                min_samples_split=5,
                class_weight="balanced_subsample",
                random_state=random_seed,
                n_jobs=-1,
            ),
            "params": {
                "n_estimators": rf_estimators,
                "max_depth": rf_depth,
                "min_samples_split": 5,
                "class_weight": "balanced_subsample",
            },
        },
        "xgboost": {
            "estimator": XGBClassifier(
                n_estimators=xgb_estimators,
                max_depth=xgb_depth,
                learning_rate=xgb_lr,
                subsample=0.85,
                colsample_bytree=0.85,
                scale_pos_weight=scale_pos_weight,
                eval_metric="logloss",
                random_state=random_seed,
                n_jobs=1,
            ),
            "params": {
                "n_estimators": xgb_estimators,
                "max_depth": xgb_depth,
                "learning_rate": xgb_lr,
                "scale_pos_weight": scale_pos_weight,
            },
        },
    }

    trained_models: List[Dict[str, Any]] = []
    skf = StratifiedKFold(n_splits=min(cv_folds, max(2, pos_count)), shuffle=True, random_state=random_seed)

    for algo in selected_algos:
        if algo not in candidates:
            continue
        spec = candidates[algo]
        preprocessor = build_preprocessor(numeric_cols, categorical_cols)
        pipeline = Pipeline(
            steps=[
                ("feature_engineer", ChurnFeatureEngineer()),
                ("preprocessor", preprocessor),
                ("classifier", spec["estimator"]),
            ]
        )

        # Cross-validation ROC-AUC on training split only
        cv_scores = cross_val_score(pipeline, df_train, y_train, cv=skf, scoring="roc_auc")
        cv_roc_auc = round(float(cv_scores.mean()), 4)

        # Fit on full training split
        pipeline.fit(df_train, y_train)

        # Validation threshold optimization
        val_probs = pipeline.predict_proba(df_val)[:, 1]
        thresh_info = find_optimal_threshold(y_val, val_probs)
        opt_thresh = thresh_info["optimal_threshold"]

        # Unbiased evaluation on held-out test split
        test_probs = pipeline.predict_proba(df_test)[:, 1]
        test_metrics = evaluate_binary_classifier(y_test, test_probs, threshold=opt_thresh)
        test_metrics["cv_roc_auc"] = cv_roc_auc
        test_metrics["threshold_curve"] = thresh_info["threshold_curve"]

        # Composite ranking score (PR-AUC + ROC-AUC + F1, never accuracy alone)
        composite_score = round(
            0.40 * test_metrics["pr_auc"]
            + 0.35 * test_metrics["roc_auc"]
            + 0.25 * test_metrics["f1_score"],
            4,
        )
        test_metrics["composite_score"] = composite_score

        feature_importance = _extract_global_feature_importance(pipeline, algo)

        model_uuid = str(uuid.uuid4())
        # Save background sample (up to 100 training rows) for SHAP
        background_df = df_train.head(100).copy()
        bundle = {
            "pipeline": pipeline,
            "algorithm": algo,
            "optimal_threshold": opt_thresh,
            "numeric_cols": numeric_cols,
            "categorical_cols": categorical_cols,
            "background_sample": background_df,
            "dataset_version_id": dataset_version_id,
            "random_seed": random_seed,
        }
        artifact_path = store.save_bundle(organization_id, model_uuid, bundle)

        mlflow_run_id = None
        if mlflow_enabled and mlflow_experiment_id is not None:
            try:
                with mlflow.start_run(experiment_id=mlflow_experiment_id, run_name=algo) as run:
                    mlflow_run_id = run.info.run_id
                    mlflow.log_params(
                        {
                            "algorithm": algo,
                            "random_seed": random_seed,
                            "dataset_version_id": dataset_version_id,
                            **spec["params"],
                        }
                    )
                    mlflow.log_metrics(
                        {
                            "roc_auc": test_metrics["roc_auc"],
                            "pr_auc": test_metrics["pr_auc"],
                            "f1_score": test_metrics["f1_score"],
                            "precision": test_metrics["precision"],
                            "recall": test_metrics["recall"],
                            "brier_score": test_metrics["brier_score"],
                            "cv_roc_auc": cv_roc_auc,
                        }
                    )
                    mlflow.log_artifact(artifact_path)
            except Exception as exc:
                logger.warning("MLflow run logging failed for %s: %s", algo, exc)

        trained_models.append(
            {
                "model_uuid": model_uuid,
                "algorithm": algo,
                "optimal_threshold": opt_thresh,
                "hyperparameters": spec["params"],
                "metrics": test_metrics,
                "feature_importance": feature_importance,
                "baseline_stats": baseline_stats,
                "artifact_path": artifact_path,
                "mlflow_run_id": mlflow_run_id,
                "mlflow_experiment_id": mlflow_experiment_id,
            }
        )

    trained_models.sort(key=lambda m: m["metrics"]["composite_score"], reverse=True)
    best_algo = trained_models[0]["algorithm"] if trained_models else None

    return {
        "mlflow_experiment_id": mlflow_experiment_id,
        "label_source": label_source,
        "recommended_candidate": best_algo,
        "split_sizes": {
            "train": len(df_train),
            "validation": len(df_val),
            "test": len(df_test),
        },
        "models": trained_models,
    }
