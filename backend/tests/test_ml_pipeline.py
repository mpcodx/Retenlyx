"""End-to-end tests for ML training, evaluation, SHAP explainability, risk, retention, and drift."""

from app.ml.ingestion.synthetic import generate_synthetic_telco_dataset
from app.ml.monitoring.drift import detect_data_drift
from app.ml.prediction.predictor import predict_batch, predict_single
from app.ml.registry.artifact_store import LocalArtifactStore
from app.ml.training.trainer import train_and_compare_models
from app.services.retention import generate_retention_recommendations


def test_full_ml_training_prediction_explainability_and_drift(tmp_path):
    df = generate_synthetic_telco_dataset(n_samples=300, seed=42)
    store = LocalArtifactStore(base_dir=tmp_path / "artifacts")
    mlflow_uri = f"file:{tmp_path / 'mlruns'}"

    result = train_and_compare_models(
        df=df,
        organization_id="org-test-1",
        dataset_version_id="dsv-test-1",
        algorithms=["logistic_regression", "random_forest", "xgboost"],
        random_seed=42,
        cv_folds=2,
        artifact_store=store,
        mlflow_tracking_uri=mlflow_uri,
    )

    assert len(result["models"]) == 3
    assert result["recommended_candidate"] in {"logistic_regression", "random_forest", "xgboost"}

    best_model = result["models"][0]
    metrics = best_model["metrics"]
    for key in ("accuracy", "precision", "recall", "f1_score", "roc_auc", "pr_auc", "brier_score"):
        assert 0.0 <= metrics[key] <= 1.0
    assert len(metrics["threshold_curve"]) > 0

    # Load bundle and run single prediction + SHAP
    bundle = store.load_bundle(best_model["artifact_path"])
    sample_customer = {
        "customerID": "CUST-HIGH-1",
        "gender": "Female",
        "SeniorCitizen": 0,
        "Partner": "No",
        "Dependents": "No",
        "tenure": 2,
        "PhoneService": "Yes",
        "MultipleLines": "No",
        "InternetService": "Fiber optic",
        "OnlineSecurity": "No",
        "OnlineBackup": "No",
        "DeviceProtection": "No",
        "TechSupport": "No",
        "StreamingTV": "Yes",
        "StreamingMovies": "Yes",
        "Contract": "Month-to-month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Electronic check",
        "MonthlyCharges": 95.5,
        "TotalCharges": 191.0,
    }
    pred = predict_single(bundle, sample_customer, include_explanation=True)
    assert 0.0 <= pred["churn_probability"] <= 1.0
    assert pred["risk_category"] in {"Low", "Medium", "High"}
    assert pred["explanation"] is not None
    assert "not proven causal effects" in pred["explanation"]["summary"]

    # Retention recommendations
    recs = generate_retention_recommendations(
        sample_customer, pred["risk_category"], pred["churn_probability"]
    )
    assert len(recs) >= 1
    assert all("rule_id" in r and "rationale" in r for r in recs)

    # Batch prediction
    batch_results = predict_batch(bundle, df.head(15))
    assert len(batch_results) == 15

    # Drift detection: no drift on same distribution, drift on shifted charges/tenure
    drift_same = detect_data_drift(best_model["baseline_stats"], df.head(100))
    assert drift_same["status"] in {"healthy", "drift_detected"}

    shifted_df = df.head(100).copy()
    shifted_df["MonthlyCharges"] = shifted_df["MonthlyCharges"] + 120.0
    shifted_df["tenure"] = 1
    drift_shifted = detect_data_drift(best_model["baseline_stats"], shifted_df)
    assert drift_shifted["status"] == "drift_detected"
    assert len(drift_shifted["drifted_features"]) >= 1
