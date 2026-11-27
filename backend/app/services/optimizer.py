"""Constrained Retention Budget Optimizer using MILP (scipy.optimize.milp)."""

from typing import Any, Dict, List

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def optimize_retention_budget(
    customers: List[Dict[str, Any]],
    total_budget: float,
    max_interventions: int,
    objective: str = "net_value",  # net_value or retained_customers
    default_intervention_cost: float = 45.0,
) -> Dict[str, Any]:
    """Select optimal subset of eligible customers under budget and operational capacity."""
    eligible: List[Dict[str, Any]] = []
    for c in customers:
        prob = float(c.get("latest_churn_probability") or 0.0)
        mrr = float(c.get("monthly_charges") or 0.0)
        if prob < 0.25 or mrr <= 0.0:
            continue

        # Estimated uplift heuristic (or CATE if provided)
        est_uplift = float(c.get("estimated_uplift") or min(0.35, prob * 0.45))
        cost = float(c.get("intervention_cost") or default_intervention_cost)
        expected_saved_arr = mrr * 12.0 * est_uplift
        net_val = expected_saved_arr - cost

        if objective == "net_value" and net_val <= 0:
            continue

        eligible.append(
            {
                "customer_id": str(c.get("id")),
                "external_customer_id": c.get("external_customer_id"),
                "churn_probability": round(prob, 4),
                "monthly_charges": round(mrr, 2),
                "estimated_uplift": round(est_uplift, 4),
                "intervention_cost": round(cost, 2),
                "expected_saved_arr": round(expected_saved_arr, 2),
                "net_value": round(net_val, 2),
            }
        )

    if not eligible or total_budget <= 0 or max_interventions <= 0:
        return {
            "objective": objective,
            "budget_available": total_budget,
            "budget_used": 0.0,
            "capacity_limit": max_interventions,
            "selected_count": 0,
            "expected_total_saved_arr": 0.0,
            "expected_net_value": 0.0,
            "selected_customers": [],
            "explanation": "No eligible positive-ROI customers or zero budget/capacity.",
        }

    n = len(eligible)
    costs = np.array([e["intervention_cost"] for e in eligible], dtype=float)
    ones = np.ones(n, dtype=float)

    if objective == "retained_customers":
        rewards = np.array([e["estimated_uplift"] for e in eligible], dtype=float)
    else:
        rewards = np.array([e["net_value"] for e in eligible], dtype=float)

    # Minimize -rewards^T x subject to costs^T x <= budget, sum(x) <= max_interventions, x in {0, 1}
    A = np.vstack([costs, ones])
    ub = np.array([float(total_budget), float(max_interventions)])
    lb = np.array([-np.inf, -np.inf])

    res = milp(
        c=-rewards,
        integrality=np.ones(n),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(A, lb, ub),
    )

    if res.success and res.x is not None:
        chosen = [eligible[i] for i in range(n) if res.x[i] > 0.5]
    else:
        # Deterministic greedy fallback sorted by ROI ratio
        eligible_sorted = sorted(
            eligible, key=lambda x: x["net_value"] / max(x["intervention_cost"], 1.0), reverse=True
        )
        chosen = []
        spent = 0.0
        for item in eligible_sorted:
            if len(chosen) >= max_interventions:
                break
            if spent + item["intervention_cost"] <= total_budget:
                chosen.append(item)
                spent += item["intervention_cost"]

    chosen.sort(key=lambda x: x["net_value"], reverse=True)
    budget_used = round(sum(x["intervention_cost"] for x in chosen), 2)
    saved_arr = round(sum(x["expected_saved_arr"] for x in chosen), 2)
    net_total = round(sum(x["net_value"] for x in chosen), 2)

    return {
        "objective": objective,
        "budget_available": round(total_budget, 2),
        "budget_used": budget_used,
        "capacity_limit": max_interventions,
        "eligible_pool": n,
        "selected_count": len(chosen),
        "expected_total_saved_arr": saved_arr,
        "expected_net_value": net_total,
        "selected_customers": chosen[:50],
        "explanation": (
            f"MILP optimizer selected {len(chosen)} of {n} eligible customers within "
            f"${total_budget:.2f} budget and {max_interventions} capacity, maximizing {objective}."
        ),
    }
