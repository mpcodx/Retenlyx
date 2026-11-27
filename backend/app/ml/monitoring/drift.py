"""Data drift detection (PSI & KS-test) and prediction distribution monitoring."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

from app.ml.features.engineer import ChurnFeatureEngineer


def _compute_psi(expected_counts: List[int], actual_values: np.ndarray, bin_edges: List[float]) -> float:
    """Calculate Population Stability Index (PSI) between reference histogram and current values."""
    if len(actual_values) == 0 or len(bin_edges) < 2:
        return 0.0
    actual_counts, _ = np.histogram(actual_values, bins=np.array(bin_edges))
    exp_pct = np.maximum(np.array(expected_counts, dtype=float) / max(sum(expected_counts), 1), 1e-4)
    act_pct = np.maximum(actual_counts.astype(float) / max(len(actual_values), 1), 1e-4)
    psi = float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))
    return round(max(0.0, psi), 4)


def detect_data_drift(
    baseline_stats: Dict[str, Any],
    current_df: pd.DataFrame,
    psi_threshold: float = 0.20,
) -> Dict[str, Any]:
    """Compare current input feature distributions against training baseline stats."""
    engineer = ChurnFeatureEngineer()
    current_eng = engineer.transform(current_df)

    numeric_drift: Dict[str, Dict[str, Any]] = {}
    categorical_drift: Dict[str, Dict[str, Any]] = {}
    drifted_features: List[str] = []

    for col, ref in baseline_stats.get("numeric", {}).items():
        if col not in current_eng.columns:
            continue
        series = current_eng[col].dropna().to_numpy(dtype=float)
        if len(series) < 5:
            continue
        psi = _compute_psi(ref["hist_counts"], series, ref["hist_edges"])
        # Synthetic reference sample from mean/std for KS indicator
        rng = np.random.default_rng(42)
        ref_sample = rng.normal(ref["mean"], max(ref["std"], 1e-4), size=min(500, max(50, len(series))))
        ks_stat, ks_p = ks_2samp(ref_sample, series)
        is_drifted = psi >= psi_threshold
        if is_drifted:
            drifted_features.append(col)
        numeric_drift[col] = {
            "psi": psi,
            "ks_statistic": round(float(ks_stat), 4),
            "ks_p_value": round(float(ks_p), 4),
            "baseline_mean": ref["mean"],
            "current_mean": round(float(series.mean()), 4),
            "drifted": is_drifted,
        }

    for col, ref_dist in baseline_stats.get("categorical", {}).items():
        if col not in current_eng.columns:
            continue
        vc = current_eng[col].fillna("Missing").astype(str).value_counts(normalize=True).to_dict()
        all_keys = set(ref_dist.keys()) | set(vc.keys())
        tvd = 0.5 * sum(abs(ref_dist.get(k, 0.0) - vc.get(k, 0.0)) for k in all_keys)
        is_drifted = tvd >= 0.15
        if is_drifted:
            drifted_features.append(col)
        categorical_drift[col] = {
            "total_variation_distance": round(float(tvd), 4),
            "drifted": is_drifted,
        }

    total_checked = len(numeric_drift) + len(categorical_drift)
    drift_ratio = round(len(drifted_features) / max(total_checked, 1), 4)
    overall_status = (
        "drift_detected" if drifted_features else ("no_data" if total_checked == 0 else "healthy")
    )

    return {
        "status": overall_status,
        "drifted_features": drifted_features,
        "drift_ratio": drift_ratio,
        "psi_threshold": psi_threshold,
        "numeric_drift": numeric_drift,
        "categorical_drift": categorical_drift,
        "retraining_recommended": len(drifted_features) >= 2,
    }
