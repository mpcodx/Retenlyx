"""Privacy-Preserving Cross-Organization Benchmarking with minimum cohort k-anonymity."""

from typing import Any, Dict, List


MIN_COHORT_ORGS = 3
MIN_COHORT_CUSTOMERS = 25


def compute_privacy_preserving_benchmarks(
    org_metrics: List[Dict[str, Any]],
    current_org_stats: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute anonymized industry benchmarks only when minimum cohort thresholds are met.

    Never exposes raw customer records or individual organization identities.
    """
    eligible_orgs = [
        o for o in org_metrics if int(o.get("customer_count") or 0) >= MIN_COHORT_CUSTOMERS
    ]
    total_customers = sum(int(o.get("customer_count") or 0) for o in eligible_orgs)

    if len(eligible_orgs) < MIN_COHORT_ORGS or total_customers < MIN_COHORT_CUSTOMERS:
        return {
            "cohort_available": False,
            "min_orgs_required": MIN_COHORT_ORGS,
            "min_customers_required": MIN_COHORT_CUSTOMERS,
            "current_eligible_orgs": len(eligible_orgs),
            "your_organization": current_org_stats,
            "industry_benchmark": None,
            "privacy_notice": (
                "Aggregate industry benchmarks are suppressed until minimum k-anonymity cohort "
                f"thresholds ({MIN_COHORT_ORGS} organizations, {MIN_COHORT_CUSTOMERS}+ customers) are met."
            ),
        }

    avg_churn_risk = round(
        sum(float(o["avg_churn_probability"]) for o in eligible_orgs) / len(eligible_orgs), 4
    )
    avg_mrr = round(sum(float(o["avg_mrr"]) for o in eligible_orgs) / len(eligible_orgs), 2)
    avg_tenure = round(sum(float(o["avg_tenure"]) for o in eligible_orgs) / len(eligible_orgs), 1)

    return {
        "cohort_available": True,
        "participating_orgs_count": len(eligible_orgs),
        "total_anonymized_customers": total_customers,
        "your_organization": current_org_stats,
        "industry_benchmark": {
            "avg_predicted_churn_probability": avg_churn_risk,
            "avg_monthly_charges": avg_mrr,
            "avg_tenure_months": avg_tenure,
        },
        "privacy_notice": (
            "All benchmarks are strictly anonymized aggregate statistics meeting minimum cohort "
            "thresholds. No raw customer or organization data is shared across tenants."
        ),
    }
