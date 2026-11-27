"""Model evaluation, calibration metrics, and threshold optimization."""

from typing import Any, Dict, List

import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def find_optimal_threshold(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    min_thresh: float = 0.15,
    max_thresh: float = 0.85,
    step: float = 0.05,
) -> Dict[str, Any]:
    """Sweep probability thresholds to find F1-maximizing operating point."""
    best_threshold = 0.50
    best_f1 = -1.0
    curve: List[Dict[str, float]] = []

    thresholds = np.arange(min_thresh, max_thresh + 1e-9, step)
    for t in thresholds:
        t_val = round(float(t), 2)
        preds = (y_prob >= t_val).astype(int)
        p = float(precision_score(y_true, preds, zero_division=0))
        r = float(recall_score(y_true, preds, zero_division=0))
        f1 = float(f1_score(y_true, preds, zero_division=0))
        curve.append(
            {
                "threshold": t_val,
                "precision": round(p, 4),
                "recall": round(r, 4),
                "f1": round(f1, 4),
            }
        )
        if f1 > best_f1:
            best_f1 = f1
            best_threshold = t_val

    return {
        "optimal_threshold": best_threshold,
        "best_f1": round(best_f1, 4),
        "threshold_curve": curve,
    }


def evaluate_binary_classifier(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.50,
) -> Dict[str, Any]:
    """Calculate comprehensive classification, ranking, and calibration metrics."""
    y_pred = (y_prob >= threshold).astype(int)

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = [int(x) for x in cm.ravel()]

    # Handle edge cases where only one class is present
    unique_classes = np.unique(y_true)
    roc_auc = float(roc_auc_score(y_true, y_prob)) if len(unique_classes) > 1 else 0.0
    pr_auc = float(average_precision_score(y_true, y_prob)) if len(unique_classes) > 1 else 0.0

    brier = float(brier_score_loss(y_true, y_prob))
    cal_curve_data: List[Dict[str, float]] = []
    if len(unique_classes) > 1 and len(y_true) >= 10:
        prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=5, strategy="uniform")
        cal_curve_data = [
            {"mean_predicted": round(float(mp), 4), "fraction_positive": round(float(pt), 4)}
            for pt, mp in zip(prob_true, prob_pred)
        ]

    report = classification_report(
        y_true, y_pred, target_names=["Retained", "Churned"], output_dict=True, zero_division=0
    )

    return {
        "threshold": round(float(threshold), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(roc_auc, 4),
        "pr_auc": round(pr_auc, 4),
        "brier_score": round(brier, 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "classification_report": report,
        "calibration_curve": cal_curve_data,
    }
