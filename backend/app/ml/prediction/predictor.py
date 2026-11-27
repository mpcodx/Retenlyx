"""Prediction & Customer Risk Scoring Engine."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.ml.explainability.shap_explainer import explain_single_prediction


def _align_expected_columns(bundle: Dict[str, Any], df: pd.DataFrame) -> pd.DataFrame:
    """Ensure all columns expected by the fitted ColumnTransformer exist (missing -> NaN)."""
    out = df.copy()
    expected = list(bundle.get("numeric_cols", [])) + list(
        bundle.get("categorical_cols", [])
    )
    for col in expected:
        if col not in out.columns:
            out[col] = np.nan
    return out


def compute_risk_profile(
    churn_probability: float,
    high_threshold: float = 0.70,
    medium_threshold: float = 0.40,
) -> Dict[str, Any]:
    """Map churn probability to risk category, risk score (0-100), and health score (0-100)."""
    prob = max(0.0, min(1.0, float(churn_probability)))
    if prob >= high_threshold:
        category = "High"
    elif prob >= medium_threshold:
        category = "Medium"
    else:
        category = "Low"

    risk_score = round(prob * 100.0, 2)
    health_score = round((1.0 - prob) * 100.0, 2)

    return {
        "risk_category": category,
        "risk_score": risk_score,
        "health_score": health_score,
        "estimation_notice": (
            "Estimated churn risk based on historical model patterns; "
            "not a guarantee of future customer behavior."
        ),
    }


def predict_single(
    bundle: Dict[str, Any],
    customer_data: Dict[str, Any],
    threshold: float | None = None,
    high_threshold: float = 0.70,
    medium_threshold: float = 0.40,
    include_explanation: bool = True,
) -> Dict[str, Any]:
    """Run calibrated probability prediction, risk scoring, and SHAP explanation."""
    pipeline = bundle["pipeline"]
    used_threshold = float(
        threshold if threshold is not None else bundle.get("optimal_threshold", 0.50)
    )
    row_df = _align_expected_columns(bundle, pd.DataFrame([customer_data]))
    prob = float(pipeline.predict_proba(row_df)[0, 1])
    predicted_label = int(prob >= used_threshold)
    risk = compute_risk_profile(prob, high_threshold=high_threshold, medium_threshold=medium_threshold)

    explanation = (
        explain_single_prediction(bundle, row_df)
        if include_explanation
        else None
    )

    return {
        "churn_probability": round(prob, 4),
        "predicted_label": predicted_label,
        "threshold_used": round(used_threshold, 4),
        **risk,
        "explanation": explanation,
    }


def predict_batch(
    bundle: Dict[str, Any],
    df: pd.DataFrame,
    threshold: float | None = None,
    high_threshold: float = 0.70,
    medium_threshold: float = 0.40,
) -> List[Dict[str, Any]]:
    """Run vectorized batch predictions on a DataFrame."""
    pipeline = bundle["pipeline"]
    used_threshold = float(
        threshold if threshold is not None else bundle.get("optimal_threshold", 0.50)
    )
    aligned_df = _align_expected_columns(bundle, df)
    probs = pipeline.predict_proba(aligned_df)[:, 1]
    results: List[Dict[str, Any]] = []
    for idx, prob_raw in enumerate(probs):
        prob = float(prob_raw)
        risk = compute_risk_profile(
            prob, high_threshold=high_threshold, medium_threshold=medium_threshold
        )
        ext_id = (
            str(df.iloc[idx]["customerID"])
            if "customerID" in df.columns
            else str(df.iloc[idx].get("external_customer_id", f"row-{idx + 1}"))
        )
        results.append(
            {
                "external_customer_id": ext_id,
                "churn_probability": round(prob, 4),
                "predicted_label": int(prob >= used_threshold),
                "threshold_used": round(used_threshold, 4),
                **risk,
            }
        )
    return results
