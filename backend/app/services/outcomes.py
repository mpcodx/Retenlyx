"""Continuous Learning & Verified Outcome Feedback Analytics."""

from collections import defaultdict
from typing import Any, Dict, List


def summarize_outcome_feedback(outcomes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize verified outcomes, intervention effectiveness, and calibration error."""
    if not outcomes:
        return {
            "total_verified_outcomes": 0,
            "observed_retention_rate": None,
            "total_intervention_cost": 0.0,
            "total_verified_revenue": 0.0,
            "net_roi": None,
            "calibration_gap": None,
            "by_intervention": [],
        }

    total = len(outcomes)
    retained = sum(1 for o in outcomes if not o["actual_churned"])
    total_cost = sum(float(o.get("intervention_cost") or 0.0) for o in outcomes)
    total_rev = sum(float(o.get("revenue_outcome") or 0.0) for o in outcomes if not o["actual_churned"])

    pred_probs = [float(o["predicted_probability"]) for o in outcomes if o.get("predicted_probability") is not None]
    obs_churn = [1.0 if o["actual_churned"] else 0.0 for o in outcomes if o.get("predicted_probability") is not None]
    cal_gap = (
        round(abs((sum(pred_probs) / len(pred_probs)) - (sum(obs_churn) / len(obs_churn))), 4)
        if pred_probs
        else None
    )

    by_int: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "retained": 0, "cost": 0.0, "revenue": 0.0}
    )
    for o in outcomes:
        key = str(o.get("actual_intervention") or o.get("recommended_intervention") or "None")
        g = by_int[key]
        g["count"] += 1
        if not o["actual_churned"]:
            g["retained"] += 1
            g["revenue"] += float(o.get("revenue_outcome") or 0.0)
        g["cost"] += float(o.get("intervention_cost") or 0.0)

    breakdown = [
        {
            "intervention": k,
            "count": v["count"],
            "retention_rate": round(v["retained"] / v["count"], 4),
            "cost": round(v["cost"], 2),
            "verified_revenue": round(v["revenue"], 2),
        }
        for k, v in by_int.items()
    ]

    return {
        "total_verified_outcomes": total,
        "observed_retention_rate": round(retained / total, 4),
        "total_intervention_cost": round(total_cost, 2),
        "total_verified_revenue": round(total_rev, 2),
        "net_roi": round((total_rev - total_cost) / total_cost, 4) if total_cost > 0 else None,
        "calibration_gap": cal_gap,
        "by_intervention": breakdown,
    }
