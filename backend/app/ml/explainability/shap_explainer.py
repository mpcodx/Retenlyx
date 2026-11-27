"""SHAP explainability engine with correlation vs causation disclaimer."""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import shap

from app.core.logging import get_logger

logger = get_logger(__name__)

CAUSATION_DISCLAIMER = (
    "Feature attributions reflect statistical model contributions and correlations "
    "learned from historical data, not proven causal effects."
)


def explain_single_prediction(
    bundle: Dict[str, Any],
    row_df: pd.DataFrame,
    top_k: int = 5,
) -> Dict[str, Any]:
    """Compute local positive and negative churn contributors for a single customer."""
    pipeline = bundle["pipeline"]
    algorithm = bundle.get("algorithm", "")
    engineer = pipeline.named_steps["feature_engineer"]
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]

    X_eng = engineer.transform(row_df)
    X_proc = preprocessor.transform(X_eng)

    try:
        raw_names = list(preprocessor.get_feature_names_out())
        feature_names = [n.replace("num__", "").replace("cat__", "") for n in raw_names]
    except Exception:
        feature_names = [f"feature_{i}" for i in range(X_proc.shape[1])]

    base_value: Optional[float] = None
    shap_vals: Optional[np.ndarray] = None
    method = "shap"

    try:
        if algorithm in ("random_forest", "xgboost"):
            explainer = shap.TreeExplainer(classifier)
            raw_shap = explainer.shap_values(X_proc)
            if isinstance(raw_shap, list):
                shap_vals = np.asarray(raw_shap[1][0], dtype=float)
                ev = explainer.expected_value
                base_value = float(ev[1] if isinstance(ev, (list, np.ndarray)) else ev)
            elif getattr(raw_shap, "ndim", 1) == 3:
                shap_vals = np.asarray(raw_shap[0, :, 1], dtype=float)
                ev = explainer.expected_value
                base_value = float(ev[1] if isinstance(ev, (list, np.ndarray)) else ev)
            else:
                shap_vals = np.asarray(raw_shap[0], dtype=float)
                ev = explainer.expected_value
                base_value = float(ev[0] if isinstance(ev, (list, np.ndarray)) else ev)
        elif algorithm == "logistic_regression" and "background_sample" in bundle:
            bg_eng = engineer.transform(bundle["background_sample"])
            bg_proc = preprocessor.transform(bg_eng)
            explainer = shap.LinearExplainer(classifier, bg_proc)
            raw_shap = explainer.shap_values(X_proc)
            shap_vals = np.asarray(raw_shap[0], dtype=float)
            base_value = float(explainer.expected_value)
    except Exception as exc:
        logger.warning("SHAP computation fallback (%s): %s", algorithm, exc)

    # Deterministic fallback using linear/importance attribution if SHAP fails
    if shap_vals is None:
        method = "model_attribution"
        if hasattr(classifier, "coef_"):
            shap_vals = np.asarray(classifier.coef_[0] * X_proc[0], dtype=float)
        elif hasattr(classifier, "feature_importances_"):
            shap_vals = np.asarray(classifier.feature_importances_ * np.abs(X_proc[0]), dtype=float)
        else:
            shap_vals = np.zeros(X_proc.shape[1], dtype=float)

    contributions = [
        {"feature": name, "contribution": round(float(val), 4)}
        for name, val in zip(feature_names, shap_vals)
    ]

    positives = sorted(
        [c for c in contributions if c["contribution"] > 0],
        key=lambda x: x["contribution"],
        reverse=True,
    )[:top_k]

    negatives = sorted(
        [c for c in contributions if c["contribution"] < 0],
        key=lambda x: x["contribution"],
    )[:top_k]

    top_pos_str = ", ".join(f"{c['feature']} (+{c['contribution']:.3f})" for c in positives[:3])
    top_neg_str = ", ".join(f"{c['feature']} ({c['contribution']:.3f})" for c in negatives[:3])
    summary = (
        f"Top risk-increasing factors: {top_pos_str or 'None'}. "
        f"Top risk-reducing factors: {top_neg_str or 'None'}. "
        f"{CAUSATION_DISCLAIMER}"
    )

    return {
        "method": method,
        "base_value": round(base_value, 4) if base_value is not None else None,
        "positive_contributors": positives,
        "negative_contributors": negatives,
        "summary": summary,
    }
