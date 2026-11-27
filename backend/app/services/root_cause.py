"""Churn Root Cause Discovery across segments, plans, payment, tenure, and VoC."""

from collections import defaultdict
from typing import Any, Dict, List


def discover_churn_root_causes(
    customers: List[Dict[str, Any]],
    communications: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Identify recurring high-risk & observed-churn patterns across customer dimensions."""
    dimensions = [
        ("contract", "Contract Type"),
        ("payment_method", "Payment Method"),
        ("internet_service", "Internet Service"),
    ]

    patterns: List[Dict[str, Any]] = []
    for field, label in dimensions:
        groups: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "high_risk": 0, "observed_total": 0, "observed_churned": 0, "prob_sum": 0.0}
        )
        for c in customers:
            key = str(c.get(field) or "Unknown")
            g = groups[key]
            g["count"] += 1
            if c.get("risk_category") == "High":
                g["high_risk"] += 1
            if c.get("latest_churn_probability") is not None:
                g["prob_sum"] += float(c["latest_churn_probability"])
            if c.get("observed_churn") is not None:
                g["observed_total"] += 1
                if c["observed_churn"] is True:
                    g["observed_churned"] += 1

        for seg_val, g in groups.items():
            if g["count"] == 0:
                continue
            avg_prob = round(g["prob_sum"] / g["count"], 4)
            obs_rate = (
                round(g["observed_churned"] / g["observed_total"], 4)
                if g["observed_total"] > 0
                else None
            )
            patterns.append(
                {
                    "dimension": label,
                    "segment": seg_val,
                    "customer_count": g["count"],
                    "high_risk_count": g["high_risk"],
                    "avg_predicted_risk": avg_prob,
                    "observed_churn_rate": obs_rate,
                    "evidence_type": "observed_outcome" if obs_rate is not None else "predicted_correlation",
                }
            )

    patterns.sort(key=lambda x: x["avg_predicted_risk"], reverse=True)

    # Support / VoC topic breakdown
    topic_counts: Dict[str, Dict[str, int]] = defaultdict(
        lambda: {"mentions": 0, "cancellation_intent": 0}
    )
    for comm in communications:
        for topic in comm.get("topics") or []:
            topic_counts[topic]["mentions"] += 1
            if comm.get("cancellation_intent"):
                topic_counts[topic]["cancellation_intent"] += 1

    voc_drivers = [
        {"topic": t, **v}
        for t, v in sorted(topic_counts.items(), key=lambda kv: kv[1]["mentions"], reverse=True)
    ]

    return {
        "segment_patterns": patterns[:20],
        "voc_topic_drivers": voc_drivers,
        "methodology_notice": (
            "Patterns marked 'predicted_correlation' reflect statistical association in model scores; "
            "only 'observed_outcome' or randomized experiments validate causal drivers."
        ),
    }
