"""Tests for ChurnIQ Advanced Intelligence Expansion (Modules A-L + Tenant Isolation)."""

import numpy as np
import pytest

from app.ml.causal.uplift import run_uplift_modeling
from app.services.benchmarking import compute_privacy_preserving_benchmarks
from app.services.digital_twin import analyze_customer_communication
from app.services.experiments import evaluate_experiment_results, plan_experiment_sample_size
from app.services.optimizer import optimize_retention_budget
from app.services.revenue import compute_revenue_intelligence
from app.services.simulator import simulate_retention_scenarios


def test_causal_uplift_learners():
    rng = np.random.default_rng(42)
    X = rng.normal(0, 1, size=(120, 4))
    t = rng.binomial(1, 0.5, size=120)
    y = rng.binomial(1, np.clip(0.5 + 0.2 * t + 0.1 * X[:, 0], 0.05, 0.95))

    for learner in ("s_learner", "t_learner", "x_learner"):
        res = run_uplift_modeling(X, t, y, learner=learner, seed=42)
        assert res["learner"] == learner
        assert "ate_estimate" in res
        assert "auuc_score" in res


def test_experiment_sample_size_and_significance():
    plan = plan_experiment_sample_size(0.75, 0.08)
    assert plan["per_arm_sample_size"] > 0

    assignments = (
        [{"arm_name": "control", "observed_retained": True, "intervention_cost": 0, "revenue_outcome": 100}] * 14
        + [{"arm_name": "control", "observed_retained": False, "intervention_cost": 0, "revenue_outcome": 0}] * 16
        + [{"arm_name": "treatment_a", "observed_retained": True, "intervention_cost": 30, "revenue_outcome": 100}] * 25
        + [{"arm_name": "treatment_a", "observed_retained": False, "intervention_cost": 30, "revenue_outcome": 0}] * 5
    )
    eval_res = evaluate_experiment_results(assignments)
    treat = [a for a in eval_res["arms"] if a["arm_name"] == "treatment_a"][0]
    assert treat["statistically_significant"] is True
    assert treat["incremental_lift"] > 0.3


def test_budget_optimizer_constraints():
    customers = [
        {"id": f"c{i}", "external_customer_id": f"C{i}", "latest_churn_probability": 0.8, "monthly_charges": 100.0}
        for i in range(10)
    ]
    res = optimize_retention_budget(customers, total_budget=150.0, max_interventions=5, default_intervention_cost=45.0)
    assert res["selected_count"] == 3
    assert res["budget_used"] <= 150.0


def test_voc_revenue_simulator_and_privacy_benchmarks():
    voc = analyze_customer_communication("I want to cancel because of repeated outage and expensive bill, switching to Verizon.")
    assert voc["sentiment_label"] == "negative"
    assert voc["cancellation_intent"] is True
    assert "verizon" in voc["competitor_mentions"]

    sim = simulate_retention_scenarios(0.80, 100.0, discount_pct=15.0)
    assert len(sim["scenarios"]) == 7

    rev = compute_revenue_intelligence(
        customers=[{"id": "1", "external_customer_id": "C1", "monthly_charges": 100.0, "latest_churn_probability": 0.8, "risk_category": "High", "tenure": 3, "observed_churn": None}],
        retention_actions=[],
        outcome_feedback=[],
    )
    assert rev["predicted_risk_revenue"]["high_risk_mrr"] == 100.0

    # Privacy benchmark suppressed when < 3 eligible orgs
    bench = compute_privacy_preserving_benchmarks(
        org_metrics=[{"customer_count": 30, "avg_churn_probability": 0.4, "avg_mrr": 70, "avg_tenure": 12}],
        current_org_stats={"customer_count": 30},
    )
    assert bench["cohort_available"] is False


@pytest.mark.asyncio
async def test_intelligence_api_e2e_and_tenant_isolation(client):
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={"email": "intel_a@co.com", "password": "StrongPassword!123", "full_name": "Intel A", "organization_name": "Intel Org A"},
    )
    h_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    reg_b = await client.post(
        "/api/v1/auth/register",
        json={"email": "intel_b@co.com", "password": "StrongPassword!123", "full_name": "Intel B", "organization_name": "Intel Org B"},
    )
    h_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    c_resp = await client.post(
        "/api/v1/customers",
        headers=h_a,
        json={"external_customer_id": "TWIN-1", "tenure": 4, "contract": "Month-to-month", "monthly_charges": 95.0, "total_charges": 380.0},
    )
    c_id = c_resp.json()["id"]

    # VoC communication & Digital Twin
    comm_resp = await client.post(
        f"/api/v1/intelligence/digital-twin/{c_id}/communications",
        headers=h_a,
        json={"channel": "support_ticket", "source_ref": "ZD-99", "content": "Service is slow and I want to cancel."},
    )
    assert comm_resp.status_code == 201
    assert comm_resp.json()["cancellation_intent"] is True

    twin_a = await client.get(f"/api/v1/intelligence/digital-twin/{c_id}", headers=h_a)
    assert twin_a.status_code == 200
    assert twin_a.json()["voc_summary"]["cancellation_intent_count"] == 1

    # Tenant B cannot view Tenant A's digital twin or graph
    twin_b = await client.get(f"/api/v1/intelligence/digital-twin/{c_id}", headers=h_b)
    assert twin_b.status_code == 404

    # Agent idempotency & human approval gate
    agent_1 = await client.post(
        "/api/v1/intelligence/agents/execute",
        headers=h_a,
        json={"agent_name": "campaign_drafting", "customer_id": c_id, "idempotency_key": "draft-twin1-001"},
    )
    assert agent_1.status_code == 201
    assert agent_1.json()["approval_status"] == "pending_approval"

    agent_replay = await client.post(
        "/api/v1/intelligence/agents/execute",
        headers=h_a,
        json={"agent_name": "campaign_drafting", "customer_id": c_id, "idempotency_key": "draft-twin1-001"},
    )
    assert agent_replay.json()["idempotent_replay"] is True

    # Approve agent execution
    approve = await client.post(
        f"/api/v1/intelligence/agents/executions/{agent_1.json()['id']}/approve",
        headers=h_a,
        json={"approved": True},
    )
    assert approve.json()["approval_status"] == "executed"

    # Graph & Revenue endpoints
    graph = await client.get(f"/api/v1/intelligence/graph/{c_id}", headers=h_a)
    assert graph.status_code == 200
    assert graph.json()["node_count"] >= 3

    rev = await client.get("/api/v1/intelligence/revenue", headers=h_a)
    assert rev.status_code == 200
    assert rev.json()["historical_revenue"]["total_mrr"] == 95.0
