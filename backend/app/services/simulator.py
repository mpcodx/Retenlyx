"""Interactive Retention What-If Scenario Simulator."""

from typing import Any, Dict, List


SCENARIO_DEFINITIONS = {
    "no_intervention": {
        "label": "No Intervention (Baseline)",
        "cost": 0.0,
        "relative_risk_reduction": 0.0,
        "uncertainty": 0.03,
        "evidence_type": "observational_baseline",
    },
    "discount_offer": {
        "label": "Loyalty Discount",
        "cost": 0.0,  # computed dynamically from discount_pct * monthly_charges * 3
        "relative_risk_reduction": 0.28,
        "uncertainty": 0.08,
        "evidence_type": "simulated_heuristic_unless_ab_tested",
    },
    "priority_support": {
        "label": "Priority Support & Success Outreach",
        "cost": 45.0,
        "relative_risk_reduction": 0.22,
        "uncertainty": 0.07,
        "evidence_type": "simulated_heuristic_unless_ab_tested",
    },
    "personalized_onboarding": {
        "label": "Personalized Onboarding Concierge",
        "cost": 60.0,
        "relative_risk_reduction": 0.25,
        "uncertainty": 0.08,
        "evidence_type": "simulated_heuristic_unless_ab_tested",
    },
    "plan_change": {
        "label": "Annual Contract Upgrade Incentive",
        "cost": 75.0,
        "relative_risk_reduction": 0.34,
        "uncertainty": 0.09,
        "evidence_type": "simulated_heuristic_unless_ab_tested",
    },
    "pricing_adjustment": {
        "label": "Right-Size Pricing Plan",
        "cost": 35.0,
        "relative_risk_reduction": 0.20,
        "uncertainty": 0.07,
        "evidence_type": "simulated_heuristic_unless_ab_tested",
    },
    "engagement_campaign": {
        "label": "Targeted Engagement Campaign",
        "cost": 15.0,
        "relative_risk_reduction": 0.12,
        "uncertainty": 0.05,
        "evidence_type": "simulated_heuristic_unless_ab_tested",
    },
}


def simulate_retention_scenarios(
    baseline_churn_prob: float,
    monthly_charges: float,
    horizon_months: int = 12,
    discount_pct: float = 15.0,
    scenarios: List[str] | None = None,
    causal_cate_override: float | None = None,
) -> Dict[str, Any]:
    """Simulate retention scenarios with uncertainty bounds, costs, and net incremental value."""
    selected = scenarios or list(SCENARIO_DEFINITIONS.keys())
    prob = max(0.01, min(0.99, float(baseline_churn_prob)))
    mrr = max(0.0, float(monthly_charges))
    baseline_expected_loss = mrr * horizon_months * prob

    results: List[Dict[str, Any]] = []
    for key in selected:
        spec = SCENARIO_DEFINITIONS.get(key)
        if not spec:
            continue

        if key == "discount_offer":
            scale = min(1.5, max(0.3, discount_pct / 15.0))
            rrr = min(0.45, spec["relative_risk_reduction"] * scale)
            cost = round(mrr * (discount_pct / 100.0) * min(horizon_months, 6), 2)
            label = f"Loyalty Discount ({discount_pct:.0f}%)"
        else:
            rrr = spec["relative_risk_reduction"]
            cost = spec["cost"]
            label = spec["label"]

        if causal_cate_override is not None and key != "no_intervention":
            sim_prob = max(0.01, min(0.99, prob - max(0.0, causal_cate_override)))
            evidence = "causal_cate_estimate"
        else:
            sim_prob = max(0.01, min(0.99, prob * (1.0 - rrr)))
            evidence = spec["evidence_type"]

        unc = spec["uncertainty"]
        prob_low = round(max(0.0, sim_prob - unc), 4)
        prob_high = round(min(1.0, sim_prob + unc), 4)

        sim_expected_loss = mrr * horizon_months * sim_prob
        gross_saved = max(0.0, baseline_expected_loss - sim_expected_loss)
        net_value = gross_saved - cost

        results.append(
            {
                "scenario_key": key,
                "label": label,
                "baseline_churn_prob": round(prob, 4),
                "simulated_churn_prob": round(sim_prob, 4),
                "uncertainty_interval": [prob_low, prob_high],
                "risk_reduction_pct": round((prob - sim_prob) * 100.0, 2),
                "intervention_cost": round(cost, 2),
                "expected_revenue_saved": round(gross_saved, 2),
                "net_incremental_value": round(net_value, 2),
                "evidence_type": evidence,
            }
        )

    return {
        "baseline_churn_prob": round(prob, 4),
        "monthly_charges": round(mrr, 2),
        "horizon_months": horizon_months,
        "scenarios": results,
        "disclaimer": (
            "Simulated outcomes are scenario estimates for planning. Only randomized experiments "
            "or validated uplift models establish causal treatment effects."
        ),
    }
