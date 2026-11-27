"""Rule-based Retention Recommendation Engine with full rule traceability."""

from typing import Any, Dict, List


def generate_retention_recommendations(
    customer_data: Dict[str, Any],
    risk_category: str,
    churn_probability: float,
) -> List[Dict[str, Any]]:
    """Generate traceable retention recommendations from customer attributes and risk tier.

    NOTE: Recommendations are rule-based heuristics and do not guarantee churn
    prevention unless validated by observed retention outcome experiments.
    """
    recommendations: List[Dict[str, Any]] = []

    contract = str(customer_data.get("Contract") or customer_data.get("contract") or "")
    monthly_charges = float(
        customer_data.get("MonthlyCharges") or customer_data.get("monthly_charges") or 0.0
    )
    payment_method = str(
        customer_data.get("PaymentMethod") or customer_data.get("payment_method") or ""
    )
    tech_support = str(
        customer_data.get("TechSupport") or customer_data.get("tech_support") or ""
    )
    support_tickets = int(customer_data.get("support_tickets_count") or 0)
    tenure = int(customer_data.get("tenure") or 0)

    if risk_category == "High":
        if contract == "Month-to-month":
            recommendations.append(
                {
                    "rule_id": "RULE_HIGH_RISK_MTM_CONTRACT",
                    "rule_name": "High Risk + Month-to-Month Contract",
                    "priority": "high",
                    "recommended_action": "Offer 12-month contract upgrade incentive (10-15% loyalty discount)",
                    "rationale": (
                        f"Customer has High churn risk ({churn_probability:.1%}) and is on a "
                        "Month-to-month contract, which historically shows elevated cancellation rates."
                    ),
                }
            )
        if monthly_charges >= 70.0:
            recommendations.append(
                {
                    "rule_id": "RULE_HIGH_RISK_HIGH_CHARGES",
                    "rule_name": "High Risk + High Monthly Charges",
                    "priority": "high",
                    "recommended_action": "Conduct proactive pricing & plan-fit review",
                    "rationale": (
                        f"Customer has High churn risk ({churn_probability:.1%}) with monthly "
                        f"charges of ${monthly_charges:.2f} (>= $70.00 threshold)."
                    ),
                }
            )
        if support_tickets >= 3 or tech_support == "No":
            recommendations.append(
                {
                    "rule_id": "RULE_HIGH_RISK_SUPPORT",
                    "rule_name": "High Risk + Support Exposure",
                    "priority": "high",
                    "recommended_action": "Assign priority customer success & technical support outreach",
                    "rationale": (
                        f"Customer has High churn risk ({churn_probability:.1%}) with "
                        f"support_tickets={support_tickets}, TechSupport={tech_support or 'Unknown'}."
                    ),
                }
            )
        if not recommendations:
            recommendations.append(
                {
                    "rule_id": "RULE_HIGH_RISK_GENERAL",
                    "rule_name": "High Risk Executive Outreach",
                    "priority": "high",
                    "recommended_action": "Schedule personalized account manager check-in",
                    "rationale": (
                        f"Customer has High churn risk ({churn_probability:.1%}). "
                        "Proactive outreach recommended to assess satisfaction."
                    ),
                }
            )

    elif risk_category == "Medium":
        if payment_method == "Electronic check":
            recommendations.append(
                {
                    "rule_id": "RULE_MED_RISK_ECHECK",
                    "rule_name": "Medium Risk + Electronic Check Payment",
                    "priority": "medium",
                    "recommended_action": "Encourage enrollment in automatic bank/card autopay",
                    "rationale": (
                        f"Customer has Medium churn risk ({churn_probability:.1%}) and uses "
                        "Electronic check, which correlates with higher payment friction."
                    ),
                }
            )
        if tenure <= 12:
            recommendations.append(
                {
                    "rule_id": "RULE_MED_RISK_EARLY_TENURE",
                    "rule_name": "Medium Risk + Early Tenure",
                    "priority": "medium",
                    "recommended_action": "Enroll in 90-day onboarding & value-realization campaign",
                    "rationale": (
                        f"Customer is in early tenure ({tenure} months) with Medium risk "
                        f"({churn_probability:.1%})."
                    ),
                }
            )
        if not recommendations:
            recommendations.append(
                {
                    "rule_id": "RULE_MED_RISK_MONITOR",
                    "rule_name": "Medium Risk Value Engagement",
                    "priority": "medium",
                    "recommended_action": "Send targeted feature adoption & loyalty check-in",
                    "rationale": f"Customer has Medium churn risk ({churn_probability:.1%}).",
                }
            )

    else:
        recommendations.append(
            {
                "rule_id": "RULE_LOW_RISK_STANDARD",
                "rule_name": "Low Risk Normal Engagement",
                "priority": "low",
                "recommended_action": "Maintain standard lifecycle engagement & quarterly NPS check",
                "rationale": f"Customer has Low churn risk ({churn_probability:.1%}).",
            }
        )

    return recommendations
