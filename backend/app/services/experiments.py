"""Retention Experiment Lab: sample size planning, significance, CI, and lift."""

import math
from typing import Any, Dict, List

from scipy.stats import norm


def plan_experiment_sample_size(
    baseline_retention_rate: float = 0.75,
    minimum_detectable_effect: float = 0.05,
    alpha: float = 0.05,
    power: float = 0.80,
) -> Dict[str, int | float]:
    """Compute required sample size per arm for a two-proportion A/B test."""
    p1 = max(0.01, min(0.99, baseline_retention_rate))
    p2 = max(0.01, min(0.99, p1 + minimum_detectable_effect))
    p_bar = (p1 + p2) / 2.0

    z_alpha = norm.ppf(1.0 - alpha / 2.0)
    z_beta = norm.ppf(power)
    numerator = (
        z_alpha * math.sqrt(2.0 * p_bar * (1.0 - p_bar))
        + z_beta * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
    ) ** 2
    denom = max((p2 - p1) ** 2, 1e-6)
    per_arm = int(math.ceil(numerator / denom))
    return {
        "per_arm_sample_size": per_arm,
        "total_sample_size": per_arm * 2,
        "baseline_rate": p1,
        "target_rate": round(p2, 4),
    }


def evaluate_experiment_results(
    assignments: List[Dict[str, Any]],
    confidence_level: float = 0.95,
) -> Dict[str, Any]:
    """Compute arm retention rates, incremental lift, p-values, and 95% confidence intervals."""
    arms: Dict[str, Dict[str, Any]] = {}
    for row in assignments:
        arm = row["arm_name"]
        if arm not in arms:
            arms[arm] = {"total": 0, "observed": 0, "retained": 0, "cost": 0.0, "revenue": 0.0}
        arms[arm]["total"] += 1
        arms[arm]["cost"] += float(row.get("intervention_cost") or 0.0)
        if row.get("observed_retained") is not None:
            arms[arm]["observed"] += 1
            if row["observed_retained"]:
                arms[arm]["retained"] += 1
        arms[arm]["revenue"] += float(row.get("revenue_outcome") or 0.0)

    ctrl = arms.get("control")
    ctrl_obs = ctrl["observed"] if ctrl else 0
    ctrl_rate = (ctrl["retained"] / ctrl_obs) if ctrl and ctrl_obs > 0 else None

    z_crit = norm.ppf(1.0 - (1.0 - confidence_level) / 2.0)
    arm_summaries = []
    for arm_name, st in arms.items():
        obs = st["observed"]
        rate = (st["retained"] / obs) if obs > 0 else None

        lift = None
        p_value = None
        ci = None
        significant = False
        evidence_status = "insufficient_sample"

        if arm_name != "control" and rate is not None and ctrl_rate is not None and obs >= 15 and ctrl_obs >= 15:
            lift = round(rate - ctrl_rate, 4)
            pooled = (st["retained"] + ctrl["retained"]) / (obs + ctrl_obs)
            se_pool = math.sqrt(max(pooled * (1.0 - pooled) * (1.0 / obs + 1.0 / ctrl_obs), 1e-9))
            z_stat = (rate - ctrl_rate) / se_pool
            p_value = round(float(2.0 * (1.0 - norm.cdf(abs(z_stat)))), 4)

            se_unpool = math.sqrt(
                max((rate * (1.0 - rate) / obs) + (ctrl_rate * (1.0 - ctrl_rate) / ctrl_obs), 1e-9)
            )
            ci = [round(lift - z_crit * se_unpool, 4), round(lift + z_crit * se_unpool, 4)]
            significant = p_value < (1.0 - confidence_level)
            evidence_status = "statistically_significant" if significant else "inconclusive"

        arm_summaries.append(
            {
                "arm_name": arm_name,
                "assigned": st["total"],
                "observed_outcomes": obs,
                "retained": st["retained"],
                "retention_rate": round(rate, 4) if rate is not None else None,
                "incremental_lift": lift,
                "p_value": p_value,
                "confidence_interval": ci,
                "statistically_significant": significant,
                "evidence_status": "control_baseline" if arm_name == "control" else evidence_status,
                "total_cost": round(st["cost"], 2),
                "total_revenue": round(st["revenue"], 2),
            }
        )

    return {
        "confidence_level": confidence_level,
        "arms": arm_summaries,
        "scientific_notice": (
            "Statistical significance requires >= 15 observed outcomes per arm and p < (1 - confidence_level)."
        ),
    }
