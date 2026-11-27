"""Voice of Customer (VoC) Analyzer and Customer Digital Twin Timeline Builder."""

import re
from typing import Any, Dict, List

_NEGATIVE_WORDS = {
    "cancel",
    "cancellation",
    "terrible",
    "awful",
    "slow",
    "broken",
    "expensive",
    "overcharged",
    "outage",
    "frustrated",
    "angry",
    "unacceptable",
    "bug",
    "leaving",
    "switch",
}
_POSITIVE_WORDS = {
    "great",
    "helpful",
    "fast",
    "resolved",
    "love",
    "excellent",
    "thank",
    "happy",
    "smooth",
    "reliable",
}
_CANCELLATION_PATTERNS = [
    r"\bcancel\b",
    r"\bcancellation\b",
    r"\bclose my account\b",
    r"\bterminate\b",
    r"\bswitching to\b",
    r"\bleaving\b",
]
_COMPETITOR_KEYWORDS = ["verizon", "at&t", "att", "t-mobile", "tmobile", "comcast", "xfinity", "starlink", "competitor"]
_TOPIC_RULES = {
    "billing_pricing": ["bill", "charge", "price", "expensive", "invoice", "refund", "overcharge"],
    "network_reliability": ["outage", "slow", "disconnect", "signal", "fiber", "latency", "down"],
    "technical_support": ["ticket", "support", "agent", "wait", "unresolved", "escalation"],
    "contract_terms": ["contract", "renewal", "month-to-month", "fee", "penalty"],
    "product_features": ["feature", "app", "portal", "integration", "missing", "request"],
}


def analyze_customer_communication(content: str) -> Dict[str, Any]:
    """Extract deterministic, traceable VoC signals from authorized text communications."""
    lower = content.lower()
    tokens = set(re.findall(r"[a-z0-9'-]+", lower))

    pos_hits = len(tokens & _POSITIVE_WORDS)
    neg_hits = len(tokens & _NEGATIVE_WORDS)
    total_hits = pos_hits + neg_hits
    score = round((pos_hits - neg_hits) / max(total_hits, 1), 4) if total_hits > 0 else 0.0
    label = "negative" if score <= -0.2 else ("positive" if score >= 0.2 else "neutral")

    topics = [
        topic
        for topic, kws in _TOPIC_RULES.items()
        if any(kw in lower for kw in kws)
    ]

    complaints = [
        kw for kw in ("expensive", "overcharged", "outage", "slow", "broken", "unacceptable") if kw in lower
    ]
    feature_requests = (
        ["Requested product/portal capability"]
        if any(k in lower for k in ("feature", "wish", "add ", "request", "integration"))
        else []
    )
    competitor_mentions = [comp for comp in _COMPETITOR_KEYWORDS if comp in lower]
    cancellation_intent = any(re.search(pat, lower) for pat in _CANCELLATION_PATTERNS)
    unresolved_issue = any(k in lower for k in ("unresolved", "still broken", "no response", "escalat", "waiting"))

    return {
        "sentiment_label": label,
        "sentiment_score": score,
        "topics": topics or ["general"],
        "complaints": complaints,
        "feature_requests": feature_requests,
        "competitor_mentions": competitor_mentions,
        "cancellation_intent": cancellation_intent,
        "unresolved_issue": unresolved_issue,
    }


def build_digital_twin_timeline(
    customer: Dict[str, Any],
    events: List[Dict[str, Any]],
    communications: List[Dict[str, Any]],
    predictions: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
    actions: List[Dict[str, Any]],
    outcomes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Assemble chronological Customer Digital Twin strictly from recorded provenance."""
    timeline: List[Dict[str, Any]] = []

    for ev in events:
        timeline.append(
            {
                "timestamp": ev["occurred_at"],
                "category": ev["event_type"],
                "source": ev["source"],
                "summary": ev["summary"],
                "details": ev.get("payload", {}),
            }
        )

    for comm in communications:
        timeline.append(
            {
                "timestamp": comm["occurred_at"],
                "category": f"voc_{comm['channel']}",
                "source": comm["source_ref"],
                "summary": f"{comm['channel']} ({comm['sentiment_label']}): {comm['content'][:120]}",
                "details": {
                    "sentiment_score": comm["sentiment_score"],
                    "topics": comm["topics"],
                    "cancellation_intent": comm["cancellation_intent"],
                },
            }
        )

    for pred in predictions:
        timeline.append(
            {
                "timestamp": pred["created_at"],
                "category": "prediction",
                "source": f"model:{pred['model_version_id']}",
                "summary": f"Estimated {round(pred['churn_probability'] * 100, 1)}% churn risk ({pred['risk_category']})",
                "details": {"health_score": pred["health_score"], "threshold": pred["threshold_used"]},
            }
        )

    for act in actions:
        timeline.append(
            {
                "timestamp": act.get("executed_at") or act["created_at"],
                "category": "retention_intervention",
                "source": "retention_workflow",
                "summary": f"Intervention executed: {act['action_type']}",
                "details": {"notes": act.get("notes"), "outcome": act.get("outcome")},
            }
        )

    for out in outcomes:
        timeline.append(
            {
                "timestamp": out["created_at"],
                "category": "verified_outcome",
                "source": "outcome_feedback",
                "summary": f"Observed outcome: {'Churned' if out['actual_churned'] else 'Retained'} (Revenue ${out['revenue_outcome']})",
                "details": {"cost": out["intervention_cost"], "response": out.get("customer_response")},
            }
        )

    timeline.sort(key=lambda x: str(x["timestamp"]), reverse=True)

    return {
        "customer": customer,
        "voc_summary": {
            "total_communications": len(communications),
            "cancellation_intent_count": sum(1 for c in communications if c.get("cancellation_intent")),
            "unresolved_issues_count": sum(1 for c in communications if c.get("unresolved_issue")),
            "avg_sentiment_score": round(
                sum(float(c.get("sentiment_score") or 0.0) for c in communications) / len(communications),
                4,
            )
            if communications
            else None,
        },
        "active_recommendations": recommendations,
        "timeline": timeline,
        "provenance_notice": "All timeline entries originate strictly from recorded events, communications, predictions, and outcomes.",
    }
