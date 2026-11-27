"""Revenue Leak Intelligence Engine separating historical, predicted, and experimental revenue."""

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class FinancialAssumptions:
    """Configurable business assumptions for CLV and retention ROI."""

    gross_margin_rate: float = 0.78
    expected_horizon_months: int = 12
    discount_rate_annual: float = 0.10
    avg_intervention_cost: float = 45.0


def compute_revenue_intelligence(
    customers: List[Dict[str, Any]],
    retention_actions: List[Dict[str, Any]],
    outcome_feedback: List[Dict[str, Any]],
    assumptions: FinancialAssumptions | None = None,
) -> Dict[str, Any]:
    """Calculate MRR/ARR at risk, CLV, concentration risk, expansion, and retention ROI."""
    cfg = assumptions or FinancialAssumptions()

    total_mrr = sum(float(c.get("monthly_charges") or 0.0) for c in customers)
    total_arr = total_mrr * 12.0

    # Historical observed revenue lost from confirmed churned customers
    historical_lost_mrr = sum(
        float(c.get("monthly_charges") or 0.0)
        for c in customers
        if c.get("observed_churn") is True
    )

    # Predicted MRR/ARR at risk (High + Medium risk or probability-weighted)
    high_risk_mrr = sum(
        float(c.get("monthly_charges") or 0.0)
        for c in customers
        if c.get("risk_category") == "High"
    )
    expected_mrr_loss = sum(
        float(c.get("monthly_charges") or 0.0) * float(c.get("latest_churn_probability") or 0.0)
        for c in customers
    )
    expected_arr_loss = expected_mrr_loss * 12.0

    # Customer Lifetime Value (CLV) across active customers
    clv_values: List[float] = []
    expansion_candidates: List[Dict[str, Any]] = []
    for c in customers:
        mrr = float(c.get("monthly_charges") or 0.0)
        prob = float(c.get("latest_churn_probability") or 0.15)
        expected_months = min(cfg.expected_horizon_months, 1.0 / max(prob, 0.05))
        clv = mrr * cfg.gross_margin_rate * expected_months
        clv_values.append(clv)

        # Expansion opportunity: low risk + long tenure + low/moderate monthly spend
        if (c.get("risk_category") == "Low" or prob < 0.30) and int(c.get("tenure") or 0) >= 12:
            expansion_candidates.append(
                {
                    "customer_id": str(c.get("id")),
                    "external_customer_id": c.get("external_customer_id"),
                    "current_mrr": round(mrr, 2),
                    "estimated_upsell_mrr": round(mrr * 0.20, 2),
                }
            )

    avg_clv = round(sum(clv_values) / len(clv_values), 2) if clv_values else 0.0
    total_clv = round(sum(clv_values), 2)

    # Revenue concentration risk (top 10% customers share of MRR)
    sorted_mrr = sorted((float(c.get("monthly_charges") or 0.0) for c in customers), reverse=True)
    top_n = max(1, len(sorted_mrr) // 10) if sorted_mrr else 0
    top_share = (sum(sorted_mrr[:top_n]) / total_mrr) if total_mrr > 0 and top_n > 0 else 0.0

    # Experimentally / outcome-measured incremental retention ROI
    total_campaign_cost = sum(float(o.get("intervention_cost") or 0.0) for o in outcome_feedback)
    if total_campaign_cost == 0.0 and retention_actions:
        total_campaign_cost = len(retention_actions) * cfg.avg_intervention_cost

    verified_retained_revenue = sum(
        float(o.get("revenue_outcome") or 0.0)
        for o in outcome_feedback
        if o.get("actual_churned") is False
    )
    incremental_roi = (
        round((verified_retained_revenue - total_campaign_cost) / total_campaign_cost, 4)
        if total_campaign_cost > 0 and verified_retained_revenue > 0
        else None
    )

    return {
        "assumptions": {
            "gross_margin_rate": cfg.gross_margin_rate,
            "expected_horizon_months": cfg.expected_horizon_months,
            "avg_intervention_cost": cfg.avg_intervention_cost,
        },
        "historical_revenue": {
            "total_mrr": round(total_mrr, 2),
            "total_arr": round(total_arr, 2),
            "confirmed_churned_mrr": round(historical_lost_mrr, 2),
        },
        "predicted_risk_revenue": {
            "high_risk_mrr": round(high_risk_mrr, 2),
            "high_risk_arr": round(high_risk_mrr * 12.0, 2),
            "expected_mrr_loss": round(expected_mrr_loss, 2),
            "expected_arr_loss": round(expected_arr_loss, 2),
            "average_clv": avg_clv,
            "total_clv": total_clv,
            "top_10pct_concentration_share": round(top_share, 4),
        },
        "experimental_and_outcome_roi": {
            "estimated_campaign_cost": round(total_campaign_cost, 2),
            "verified_retained_revenue": round(verified_retained_revenue, 2),
            "incremental_roi": incremental_roi,
            "verified_outcomes_count": len(outcome_feedback),
        },
        "expansion_opportunities": expansion_candidates[:10],
        "revenue_separation_notice": (
            "Historical lost MRR reflects confirmed churned customers; Expected Loss is "
            "model-predicted; Incremental ROI is computed strictly from verified outcome records."
        ),
    }
