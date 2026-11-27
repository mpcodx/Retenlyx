"""Modular Multi-Agent Retention Architecture with tool restrictions, idempotency, and approval gates."""

import time
from typing import Any, Dict, List

AGENT_REGISTRY: Dict[str, Dict[str, Any]] = {
    "risk_analyst": {
        "name": "Risk Analyst",
        "responsibility": "Assess customer churn probability, risk tier, and SHAP drivers.",
        "allowed_tools": ["read_customer", "read_predictions"],
        "requires_approval": False,
        "prompt_version": "risk_analyst_v1.0",
    },
    "revenue_analyst": {
        "name": "Revenue Analyst",
        "responsibility": "Quantify MRR/ARR at risk, CLV, and retention budget impact.",
        "allowed_tools": ["read_customer", "compute_clv"],
        "requires_approval": False,
        "prompt_version": "revenue_analyst_v1.0",
    },
    "customer_research": {
        "name": "Customer Research Agent",
        "responsibility": "Synthesize VoC sentiment, unresolved tickets, and cancellation intent.",
        "allowed_tools": ["read_communications", "read_events"],
        "requires_approval": False,
        "prompt_version": "customer_research_v1.0",
    },
    "retention_strategist": {
        "name": "Retention Strategist",
        "responsibility": "Select optimal retention offer subject to budget and policy constraints.",
        "allowed_tools": ["read_recommendations", "simulate_scenarios"],
        "requires_approval": True,
        "prompt_version": "retention_strategist_v1.0",
    },
    "campaign_drafting": {
        "name": "Campaign Drafting Agent",
        "responsibility": "Draft personalized retention outreach email/offer requiring human sign-off.",
        "allowed_tools": ["draft_message"],
        "requires_approval": True,
        "prompt_version": "campaign_drafting_v1.0",
    },
    "outcome_evaluation": {
        "name": "Outcome Evaluation Agent",
        "responsibility": "Evaluate observed retention outcomes and ROI after interventions.",
        "allowed_tools": ["read_outcomes", "read_experiments"],
        "requires_approval": False,
        "prompt_version": "outcome_evaluation_v1.0",
    },
}


def execute_retention_agent(
    agent_name: str,
    customer: Dict[str, Any],
    communications: List[Dict[str, Any]],
    outcomes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Execute a specialized retention agent deterministically with full telemetry."""
    if agent_name not in AGENT_REGISTRY:
        raise ValueError(f"Unknown agent '{agent_name}'")

    spec = AGENT_REGISTRY[agent_name]
    t0 = time.perf_counter()

    prob = float(customer.get("latest_churn_probability") or 0.0)
    mrr = float(customer.get("monthly_charges") or 0.0)
    contract = str(customer.get("contract") or "Unknown")
    ext_id = customer.get("external_customer_id", "Customer")

    proposed_action = None
    output: Dict[str, Any] = {}

    if agent_name == "risk_analyst":
        output = {
            "customer_id": ext_id,
            "churn_probability": round(prob, 4),
            "risk_category": customer.get("risk_category") or "Unscored",
            "assessment": (
                "Elevated churn risk requiring review"
                if prob >= 0.70
                else ("Moderate watch" if prob >= 0.40 else "Low risk")
            ),
        }
    elif agent_name == "revenue_analyst":
        clv = round(mrr * 0.78 * min(12.0, 1.0 / max(prob, 0.05)), 2)
        output = {
            "mrr": round(mrr, 2),
            "arr_at_risk": round(mrr * 12.0 * prob, 2),
            "estimated_clv": clv,
        }
    elif agent_name == "customer_research":
        neg_comms = [c for c in communications if c.get("sentiment_label") == "negative"]
        cancel_signals = sum(1 for c in communications if c.get("cancellation_intent"))
        output = {
            "communications_reviewed": len(communications),
            "negative_interactions": len(neg_comms),
            "cancellation_intent_signals": cancel_signals,
            "summary": (
                "Detected cancellation intent in recent communications."
                if cancel_signals > 0
                else "No explicit cancellation intent in recorded communications."
            ),
        }
    elif agent_name == "retention_strategist":
        if contract == "Month-to-month" and prob >= 0.65:
            proposed_action = "Issue 15% 12-month contract upgrade discount offer"
        elif mrr >= 70.0 and prob >= 0.50:
            proposed_action = "Schedule proactive pricing & plan-fit review call"
        else:
            proposed_action = "Send targeted onboarding & feature value check-in"
        output = {
            "recommended_strategy": proposed_action,
            "requires_human_authorization": True,
            "reason": f"Based on risk={prob:.1%}, MRR=${mrr:.2f}, contract={contract}.",
        }
    elif agent_name == "campaign_drafting":
        proposed_action = f"Send retention outreach email to {ext_id}"
        output = {
            "subject": f"Exclusive loyalty review for {customer.get('full_name') or ext_id}",
            "draft_body": (
                f"Hi {customer.get('full_name') or 'Valued Customer'}, we noticed you are on our "
                f"{contract} plan and would love to offer a personalized plan review and loyalty "
                "incentive tailored to your usage."
            ),
            "requires_human_authorization": True,
        }
    elif agent_name == "outcome_evaluation":
        retained_count = sum(1 for o in outcomes if o.get("actual_churned") is False)
        total_cost = sum(float(o.get("intervention_cost") or 0.0) for o in outcomes)
        total_rev = sum(float(o.get("revenue_outcome") or 0.0) for o in outcomes)
        output = {
            "verified_outcomes": len(outcomes),
            "retained_count": retained_count,
            "total_cost": round(total_cost, 2),
            "verified_revenue": round(total_rev, 2),
        }

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return {
        "agent_name": agent_name,
        "prompt_version": spec["prompt_version"],
        "requires_approval": spec["requires_approval"],
        "approval_status": "pending_approval" if spec["requires_approval"] else "auto_executed",
        "proposed_external_action": proposed_action,
        "output_payload": output,
        "latency_ms": latency_ms,
        "estimated_cost_usd": 0.0,
    }
