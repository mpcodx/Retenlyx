"""FastAPI endpoints for ChurnIQ Advanced Intelligence Expansion (Modules A-L)."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext, get_tenant_context, log_audit_event, require_roles
from app.core.ai_security import detect_prompt_injection, redact_pii
from app.core.database import get_db
from app.ml.causal.uplift import run_uplift_modeling
from app.models.customer import Customer
from app.models.intelligence import (
    AgentExecution,
    CustomerCommunication,
    CustomerEvent,
    ExperimentAssignment,
    IntelligenceEdge,
    OutcomeFeedback,
    RetentionExperiment,
)
from app.models.prediction import Prediction, RetentionAction, RetentionRecommendation
from app.models.tenant import Organization
from app.services.agents import AGENT_REGISTRY, execute_retention_agent
from app.services.benchmarking import compute_privacy_preserving_benchmarks
from app.services.digital_twin import (
    analyze_customer_communication,
    build_digital_twin_timeline,
)
from app.services.experiments import evaluate_experiment_results, plan_experiment_sample_size
from app.services.graph import build_customer_intelligence_graph
from app.services.optimizer import optimize_retention_budget
from app.services.outcomes import summarize_outcome_feedback
from app.services.revenue import FinancialAssumptions, compute_revenue_intelligence
from app.services.root_cause import discover_churn_root_causes
from app.services.simulator import simulate_retention_scenarios

router = APIRouter(prefix="/intelligence", tags=["Advanced Intelligence"])


# --- Schemas ---
class EventCreate(BaseModel):
    event_type: str = Field(min_length=2, max_length=64)
    source: str = Field(default="manual", max_length=80)
    summary: str = Field(min_length=2, max_length=300)
    payload: Dict[str, Any] = Field(default_factory=dict)


class CommunicationCreate(BaseModel):
    channel: str = Field(default="support_ticket", max_length=40)
    source_ref: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=2)


class SimulatorRequest(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    baseline_churn_prob: float = Field(default=0.65, ge=0.01, le=0.99)
    monthly_charges: float = Field(default=85.0, ge=0.0)
    horizon_months: int = Field(default=12, ge=1, le=36)
    discount_pct: float = Field(default=15.0, ge=1.0, le=50.0)
    scenarios: Optional[List[str]] = None


class UpliftRequest(BaseModel):
    learner: str = Field(default="t_learner", pattern="^(s_learner|t_learner|x_learner)$")
    experiment_id: Optional[uuid.UUID] = None


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    hypothesis: str = Field(min_length=5)
    arms: List[Dict[str, Any]] = Field(
        default=[
            {"name": "control", "description": "No intervention"},
            {"name": "treatment_a", "description": "15% Loyalty Discount"},
        ]
    )
    target_sample_size: int = Field(default=200, ge=20)
    confidence_level: float = Field(default=0.95, ge=0.80, le=0.99)


class ExperimentAssignRequest(BaseModel):
    customer_id: uuid.UUID
    arm_name: str
    intervention_cost: float = 0.0


class ExperimentOutcomeRequest(BaseModel):
    customer_id: uuid.UUID
    observed_retained: bool
    revenue_outcome: float = 0.0


class AgentExecuteRequest(BaseModel):
    agent_name: str
    customer_id: uuid.UUID
    idempotency_key: str = Field(min_length=4, max_length=128)


class AgentApproveRequest(BaseModel):
    approved: bool = True


class BudgetOptimizeRequest(BaseModel):
    total_budget: float = Field(default=1000.0, ge=0.0)
    max_interventions: int = Field(default=20, ge=1, le=500)
    objective: str = Field(default="net_value", pattern="^(net_value|retained_customers)$")
    default_intervention_cost: float = Field(default=45.0, ge=1.0)


class OutcomeCreateRequest(BaseModel):
    customer_id: uuid.UUID
    prediction_id: Optional[uuid.UUID] = None
    recommended_intervention: Optional[str] = None
    actual_intervention: Optional[str] = None
    intervention_cost: float = Field(default=0.0, ge=0.0)
    customer_response: Optional[str] = None
    actual_churned: bool
    revenue_outcome: float = Field(default=0.0, ge=0.0)


def _cust_dict(c: Customer) -> Dict[str, Any]:
    return {
        "id": str(c.id),
        "external_customer_id": c.external_customer_id,
        "full_name": c.full_name,
        "contract": c.contract,
        "payment_method": c.payment_method,
        "internet_service": c.internet_service,
        "tenure": c.tenure,
        "monthly_charges": c.monthly_charges,
        "total_charges": c.total_charges,
        "latest_churn_probability": c.latest_churn_probability,
        "risk_category": c.risk_category,
        "health_score": c.health_score,
        "observed_churn": c.observed_churn,
        "retention_status": c.retention_status,
    }


async def _get_org_customer(db: AsyncSession, org_id: uuid.UUID, customer_id: uuid.UUID) -> Customer:
    res = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == org_id,
            Customer.deleted_at.is_(None),
        )
    )
    cust = res.scalar_one_or_none()
    if not cust:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    return cust


# --- C. Revenue Leak Intelligence ---
@router.get("/revenue")
async def get_revenue_intelligence(
    gross_margin_rate: float = Query(default=0.78, ge=0.1, le=1.0),
    expected_horizon_months: int = Query(default=12, ge=1, le=36),
    avg_intervention_cost: float = Query(default=45.0, ge=0.0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    custs = (
        await db.execute(
            select(Customer).where(
                Customer.organization_id == ctx.organization.id, Customer.deleted_at.is_(None)
            )
        )
    ).scalars().all()
    actions = (
        await db.execute(
            select(RetentionAction).where(RetentionAction.organization_id == ctx.organization.id)
        )
    ).scalars().all()
    outcomes = (
        await db.execute(
            select(OutcomeFeedback).where(OutcomeFeedback.organization_id == ctx.organization.id)
        )
    ).scalars().all()

    return compute_revenue_intelligence(
        customers=[_cust_dict(c) for c in custs],
        retention_actions=[{"id": str(a.id)} for a in actions],
        outcome_feedback=[
            {
                "intervention_cost": o.intervention_cost,
                "actual_churned": o.actual_churned,
                "revenue_outcome": o.revenue_outcome,
            }
            for o in outcomes
        ],
        assumptions=FinancialAssumptions(
            gross_margin_rate=gross_margin_rate,
            expected_horizon_months=expected_horizon_months,
            avg_intervention_cost=avg_intervention_cost,
        ),
    )


# --- D & E. Customer Digital Twin & Voice of Customer ---
@router.get("/digital-twin/{customer_id}")
async def get_digital_twin(
    customer_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    cust = await _get_org_customer(db, ctx.organization.id, customer_id)
    events = (
        await db.execute(
            select(CustomerEvent)
            .where(CustomerEvent.organization_id == ctx.organization.id, CustomerEvent.customer_id == cust.id)
            .order_by(desc(CustomerEvent.occurred_at))
        )
    ).scalars().all()
    comms = (
        await db.execute(
            select(CustomerCommunication)
            .where(
                CustomerCommunication.organization_id == ctx.organization.id,
                CustomerCommunication.customer_id == cust.id,
            )
            .order_by(desc(CustomerCommunication.occurred_at))
        )
    ).scalars().all()
    preds = (
        await db.execute(
            select(Prediction)
            .where(Prediction.organization_id == ctx.organization.id, Prediction.customer_id == cust.id)
            .order_by(desc(Prediction.created_at))
            .limit(20)
        )
    ).scalars().all()
    recs = (
        await db.execute(
            select(RetentionRecommendation)
            .where(
                RetentionRecommendation.organization_id == ctx.organization.id,
                RetentionRecommendation.customer_id == cust.id,
            )
            .order_by(desc(RetentionRecommendation.created_at))
        )
    ).scalars().all()
    acts = (
        await db.execute(
            select(RetentionAction)
            .where(RetentionAction.organization_id == ctx.organization.id, RetentionAction.customer_id == cust.id)
        )
    ).scalars().all()
    outs = (
        await db.execute(
            select(OutcomeFeedback)
            .where(OutcomeFeedback.organization_id == ctx.organization.id, OutcomeFeedback.customer_id == cust.id)
        )
    ).scalars().all()

    return build_digital_twin_timeline(
        customer=_cust_dict(cust),
        events=[
            {
                "occurred_at": e.occurred_at.isoformat(),
                "event_type": e.event_type,
                "source": e.source,
                "summary": e.summary,
                "payload": e.payload,
            }
            for e in events
        ],
        communications=[
            {
                "id": str(c.id),
                "occurred_at": c.occurred_at.isoformat(),
                "channel": c.channel,
                "source_ref": c.source_ref,
                "content": c.content,
                "sentiment_label": c.sentiment_label,
                "sentiment_score": c.sentiment_score,
                "topics": c.topics,
                "cancellation_intent": c.cancellation_intent,
                "unresolved_issue": c.unresolved_issue,
            }
            for c in comms
        ],
        predictions=[
            {
                "id": str(p.id),
                "created_at": p.created_at.isoformat(),
                "model_version_id": str(p.model_version_id),
                "churn_probability": p.churn_probability,
                "risk_category": p.risk_category,
                "health_score": p.health_score,
                "threshold_used": p.threshold_used,
            }
            for p in preds
        ],
        recommendations=[
            {
                "id": str(r.id),
                "rule_id": r.rule_id,
                "priority": r.priority,
                "recommended_action": r.recommended_action,
                "status": r.status,
            }
            for r in recs
        ],
        actions=[
            {
                "id": str(a.id),
                "created_at": a.created_at.isoformat(),
                "executed_at": a.executed_at.isoformat() if a.executed_at else None,
                "action_type": a.action_type,
                "notes": a.notes,
                "outcome": a.outcome,
            }
            for a in acts
        ],
        outcomes=[
            {
                "id": str(o.id),
                "created_at": o.created_at.isoformat(),
                "actual_churned": o.actual_churned,
                "revenue_outcome": o.revenue_outcome,
                "intervention_cost": o.intervention_cost,
                "customer_response": o.customer_response,
            }
            for o in outs
        ],
    )


@router.post("/digital-twin/{customer_id}/events", status_code=status.HTTP_201_CREATED)
async def add_customer_event(
    customer_id: uuid.UUID,
    payload: EventCreate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    cust = await _get_org_customer(db, ctx.organization.id, customer_id)
    ev = CustomerEvent(
        organization_id=ctx.organization.id,
        customer_id=cust.id,
        event_type=payload.event_type,
        source=payload.source,
        summary=payload.summary,
        payload=payload.payload,
    )
    db.add(ev)
    await db.commit()
    return {"id": str(ev.id), "summary": ev.summary}


@router.post("/digital-twin/{customer_id}/communications", status_code=status.HTTP_201_CREATED)
async def add_customer_communication(
    customer_id: uuid.UUID,
    payload: CommunicationCreate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    if detect_prompt_injection(payload.content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rejected: potential prompt injection pattern detected in communication.",
        )
    cust = await _get_org_customer(db, ctx.organization.id, customer_id)
    sanitized_content = redact_pii(payload.content)
    voc = analyze_customer_communication(sanitized_content)
    comm = CustomerCommunication(
        organization_id=ctx.organization.id,
        customer_id=cust.id,
        channel=payload.channel,
        source_ref=payload.source_ref,
        content=sanitized_content,
        **voc,
    )
    db.add(comm)
    await db.commit()
    return {"id": str(comm.id), **voc}


@router.delete("/digital-twin/communications/{comm_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer_communication(
    comm_id: uuid.UUID,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(CustomerCommunication).where(
            CustomerCommunication.id == comm_id,
            CustomerCommunication.organization_id == ctx.organization.id,
        )
    )
    comm = res.scalar_one_or_none()
    if not comm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Communication not found")
    await db.delete(comm)
    await db.commit()


# --- A. Retention What-If Simulator ---
@router.post("/simulator")
async def run_what_if_simulator(
    payload: SimulatorRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    prob = payload.baseline_churn_prob
    mrr = payload.monthly_charges
    if payload.customer_id:
        cust = await _get_org_customer(db, ctx.organization.id, payload.customer_id)
        prob = cust.latest_churn_probability or prob
        mrr = cust.monthly_charges or mrr

    return simulate_retention_scenarios(
        baseline_churn_prob=prob,
        monthly_charges=mrr,
        horizon_months=payload.horizon_months,
        discount_pct=payload.discount_pct,
        scenarios=payload.scenarios,
    )


# --- B. Causal AI & Uplift Modeling ---
@router.post("/causal/uplift")
async def run_causal_uplift(
    payload: UpliftRequest,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    # Use experiment assignments + customer features when available, else tenant customers
    custs = (
        await db.execute(
            select(Customer).where(
                Customer.organization_id == ctx.organization.id, Customer.deleted_at.is_(None)
            ).limit(1000)
        )
    ).scalars().all()

    if len(custs) >= 30:
        X = np.array(
            [
                [
                    float(c.tenure),
                    float(c.monthly_charges),
                    float(c.total_charges),
                    1.0 if c.contract == "Month-to-month" else 0.0,
                    float(c.support_tickets_count),
                ]
                for c in custs
            ]
        )
        rng = np.random.default_rng(42)
        if payload.experiment_id:
            assigns = (
                await db.execute(
                    select(ExperimentAssignment).where(
                        ExperimentAssignment.organization_id == ctx.organization.id,
                        ExperimentAssignment.experiment_id == payload.experiment_id,
                        ExperimentAssignment.observed_retained.is_not(None),
                    )
                )
            ).scalars().all()
            if len(assigns) >= 30:
                cust_map = {c.id: c for c in custs}
                valid = [a for a in assigns if a.customer_id in cust_map]
                X = np.array(
                    [
                        [
                            float(cust_map[a.customer_id].tenure),
                            float(cust_map[a.customer_id].monthly_charges),
                            float(cust_map[a.customer_id].total_charges),
                            1.0 if cust_map[a.customer_id].contract == "Month-to-month" else 0.0,
                            float(cust_map[a.customer_id].support_tickets_count),
                        ]
                        for a in valid
                    ]
                )
                t = np.array([0 if a.arm_name == "control" else 1 for a in valid])
                y = np.array([1 if a.observed_retained else 0 for a in valid])
                return run_uplift_modeling(X, t, y, learner=payload.learner)

        # Observational fallback from customer retention actions / observed outcomes
        t = np.array([1 if c.retention_status in ("in_progress", "retained") else 0 for c in custs])
        if len(np.unique(t)) < 2:
            t = rng.binomial(1, 0.5, size=len(custs))
        y = np.array(
            [
                (0 if c.observed_churn else 1)
                if c.observed_churn is not None
                else int((1.0 - (c.latest_churn_probability or 0.3)) >= 0.5)
                for c in custs
            ]
        )
        return run_uplift_modeling(X, t, y, learner=payload.learner)

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Uplift modeling requires at least 30 customer records in your organization.",
    )


# --- I. Retention Experiment Lab ---
@router.get("/experiments/sample-size")
async def get_sample_size_plan(
    baseline_rate: float = Query(default=0.75, ge=0.05, le=0.95),
    mde: float = Query(default=0.05, ge=0.01, le=0.40),
):
    return plan_experiment_sample_size(baseline_rate, mde)


@router.get("/experiments")
async def list_experiments(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    exps = (
        await db.execute(
            select(RetentionExperiment)
            .where(RetentionExperiment.organization_id == ctx.organization.id)
            .order_by(desc(RetentionExperiment.created_at))
        )
    ).scalars().all()
    return [
        {
            "id": str(e.id),
            "name": e.name,
            "hypothesis": e.hypothesis,
            "status": e.status,
            "arms": e.arms,
            "target_sample_size": e.target_sample_size,
            "confidence_level": e.confidence_level,
            "created_at": e.created_at,
        }
        for e in exps
    ]


@router.post("/experiments", status_code=status.HTTP_201_CREATED)
async def create_experiment(
    payload: ExperimentCreate,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    exp = RetentionExperiment(
        organization_id=ctx.organization.id,
        name=payload.name,
        hypothesis=payload.hypothesis,
        arms=payload.arms,
        target_sample_size=payload.target_sample_size,
        confidence_level=payload.confidence_level,
    )
    db.add(exp)
    await db.commit()
    return {"id": str(exp.id), "name": exp.name, "status": exp.status}


@router.post("/experiments/{exp_id}/assign", status_code=status.HTTP_201_CREATED)
async def assign_experiment_customer(
    exp_id: uuid.UUID,
    payload: ExperimentAssignRequest,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    await _get_org_customer(db, ctx.organization.id, payload.customer_id)
    assign = ExperimentAssignment(
        organization_id=ctx.organization.id,
        experiment_id=exp_id,
        customer_id=payload.customer_id,
        arm_name=payload.arm_name,
        intervention_cost=payload.intervention_cost,
    )
    db.add(assign)
    await db.commit()
    return {"id": str(assign.id), "arm_name": assign.arm_name}


@router.post("/experiments/{exp_id}/record-outcome")
async def record_experiment_outcome(
    exp_id: uuid.UUID,
    payload: ExperimentOutcomeRequest,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(ExperimentAssignment).where(
            ExperimentAssignment.organization_id == ctx.organization.id,
            ExperimentAssignment.experiment_id == exp_id,
            ExperimentAssignment.customer_id == payload.customer_id,
        )
    )
    assign = res.scalar_one_or_none()
    if not assign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found")
    assign.observed_retained = payload.observed_retained
    assign.revenue_outcome = payload.revenue_outcome
    await db.commit()
    return {"status": "recorded"}


@router.get("/experiments/{exp_id}/results")
async def get_experiment_results(
    exp_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    exp = (
        await db.execute(
            select(RetentionExperiment).where(
                RetentionExperiment.id == exp_id,
                RetentionExperiment.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not exp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    assigns = (
        await db.execute(
            select(ExperimentAssignment).where(
                ExperimentAssignment.organization_id == ctx.organization.id,
                ExperimentAssignment.experiment_id == exp.id,
            )
        )
    ).scalars().all()
    return evaluate_experiment_results(
        [
            {
                "arm_name": a.arm_name,
                "observed_retained": a.observed_retained,
                "intervention_cost": a.intervention_cost,
                "revenue_outcome": a.revenue_outcome,
            }
            for a in assigns
        ],
        confidence_level=exp.confidence_level,
    )


# --- F. Autonomous Retention Agents ---
@router.get("/agents/registry")
async def get_agent_registry():
    return AGENT_REGISTRY


@router.get("/agents/executions")
async def list_agent_executions(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(AgentExecution)
            .where(AgentExecution.organization_id == ctx.organization.id)
            .order_by(desc(AgentExecution.created_at))
            .limit(100)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "agent_name": r.agent_name,
            "customer_id": str(r.customer_id) if r.customer_id else None,
            "idempotency_key": r.idempotency_key,
            "requires_approval": r.requires_approval,
            "approval_status": r.approval_status,
            "proposed_external_action": r.proposed_external_action,
            "output_payload": r.output_payload,
            "latency_ms": r.latency_ms,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/agents/execute", status_code=status.HTTP_201_CREATED)
async def run_agent(
    payload: AgentExecuteRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    # Idempotency check prevents duplicate executions/actions
    existing = (
        await db.execute(
            select(AgentExecution).where(
                AgentExecution.organization_id == ctx.organization.id,
                AgentExecution.idempotency_key == payload.idempotency_key,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return {
            "id": str(existing.id),
            "idempotent_replay": True,
            "approval_status": existing.approval_status,
            "output_payload": existing.output_payload,
        }

    cust = await _get_org_customer(db, ctx.organization.id, payload.customer_id)
    comms = (
        await db.execute(
            select(CustomerCommunication).where(
                CustomerCommunication.organization_id == ctx.organization.id,
                CustomerCommunication.customer_id == cust.id,
            )
        )
    ).scalars().all()
    outs = (
        await db.execute(
            select(OutcomeFeedback).where(
                OutcomeFeedback.organization_id == ctx.organization.id,
                OutcomeFeedback.customer_id == cust.id,
            )
        )
    ).scalars().all()

    result = execute_retention_agent(
        payload.agent_name,
        _cust_dict(cust),
        [{"sentiment_label": c.sentiment_label, "cancellation_intent": c.cancellation_intent} for c in comms],
        [
            {
                "actual_churned": o.actual_churned,
                "intervention_cost": o.intervention_cost,
                "revenue_outcome": o.revenue_outcome,
            }
            for o in outs
        ],
    )

    exec_row = AgentExecution(
        organization_id=ctx.organization.id,
        customer_id=cust.id,
        idempotency_key=payload.idempotency_key,
        input_payload={"customer_id": str(cust.id)},
        **result,
    )
    db.add(exec_row)
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action=f"agent.{payload.agent_name}.executed",
        resource_type="agent_execution",
        resource_id=str(exec_row.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()
    return {"id": str(exec_row.id), "idempotent_replay": False, **result}


@router.post("/agents/executions/{exec_id}/approve")
async def approve_agent_execution(
    exec_id: uuid.UUID,
    payload: AgentApproveRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin"])),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(AgentExecution).where(
                AgentExecution.id == exec_id,
                AgentExecution.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")
    row.approval_status = "executed" if payload.approved else "rejected"
    row.approved_by_user_id = ctx.user.id if ctx.user else None
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="agent.execution_approved" if payload.approved else "agent.execution_rejected",
        resource_type="agent_execution",
        resource_id=str(row.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
    )
    await db.commit()
    return {"id": str(row.id), "approval_status": row.approval_status}


# --- G. Retention Budget Optimizer ---
@router.post("/budget/optimize")
async def run_budget_optimizer(
    payload: BudgetOptimizeRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    custs = (
        await db.execute(
            select(Customer).where(
                Customer.organization_id == ctx.organization.id, Customer.deleted_at.is_(None)
            )
        )
    ).scalars().all()
    return optimize_retention_budget(
        customers=[_cust_dict(c) for c in custs],
        total_budget=payload.total_budget,
        max_interventions=payload.max_interventions,
        objective=payload.objective,
        default_intervention_cost=payload.default_intervention_cost,
    )


# --- H. Churn Root Cause Discovery ---
@router.get("/root-causes")
async def get_root_causes(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    custs = (
        await db.execute(
            select(Customer).where(
                Customer.organization_id == ctx.organization.id, Customer.deleted_at.is_(None)
            )
        )
    ).scalars().all()
    comms = (
        await db.execute(
            select(CustomerCommunication).where(
                CustomerCommunication.organization_id == ctx.organization.id
            )
        )
    ).scalars().all()
    return discover_churn_root_causes(
        customers=[_cust_dict(c) for c in custs],
        communications=[
            {"topics": c.topics, "cancellation_intent": c.cancellation_intent} for c in comms
        ],
    )


# --- J. Customer Intelligence Graph ---
@router.get("/graph/{customer_id}")
async def get_customer_graph(
    customer_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    cust = await _get_org_customer(db, ctx.organization.id, customer_id)
    comms = (
        await db.execute(
            select(CustomerCommunication).where(
                CustomerCommunication.organization_id == ctx.organization.id,
                CustomerCommunication.customer_id == cust.id,
            )
        )
    ).scalars().all()
    preds = (
        await db.execute(
            select(Prediction).where(
                Prediction.organization_id == ctx.organization.id, Prediction.customer_id == cust.id
            )
        )
    ).scalars().all()
    recs = (
        await db.execute(
            select(RetentionRecommendation).where(
                RetentionRecommendation.organization_id == ctx.organization.id,
                RetentionRecommendation.customer_id == cust.id,
            )
        )
    ).scalars().all()
    acts = (
        await db.execute(
            select(RetentionAction).where(
                RetentionAction.organization_id == ctx.organization.id, RetentionAction.customer_id == cust.id
            )
        )
    ).scalars().all()
    outs = (
        await db.execute(
            select(OutcomeFeedback).where(
                OutcomeFeedback.organization_id == ctx.organization.id, OutcomeFeedback.customer_id == cust.id
            )
        )
    ).scalars().all()
    edges = (
        await db.execute(
            select(IntelligenceEdge).where(IntelligenceEdge.organization_id == ctx.organization.id)
        )
    ).scalars().all()

    return build_customer_intelligence_graph(
        customer=_cust_dict(cust),
        communications=[{"id": str(c.id), "channel": c.channel, "sentiment_label": c.sentiment_label} for c in comms],
        predictions=[
            {"id": str(p.id), "churn_probability": p.churn_probability, "risk_category": p.risk_category}
            for p in preds
        ],
        recommendations=[
            {"id": str(r.id), "rule_id": r.rule_id, "prediction_id": str(r.prediction_id) if r.prediction_id else None}
            for r in recs
        ],
        actions=[{"id": str(a.id), "action_type": a.action_type} for a in acts],
        outcomes=[{"id": str(o.id), "actual_churned": o.actual_churned, "revenue_outcome": o.revenue_outcome} for o in outs],
        stored_edges=[
            {
                "source_type": e.source_type,
                "source_id": e.source_id,
                "relation": e.relation,
                "target_type": e.target_type,
                "target_id": e.target_id,
            }
            for e in edges
        ],
    )


# --- K. Privacy-Preserving Benchmarking ---
@router.get("/benchmarks")
async def get_privacy_benchmarks(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    # Aggregate strictly per-org counts/averages; never pass raw customer rows across orgs
    agg_rows = (
        await db.execute(
            select(
                Customer.organization_id,
                func.count(Customer.id),
                func.avg(Customer.latest_churn_probability),
                func.avg(Customer.monthly_charges),
                func.avg(Customer.tenure),
            )
            .where(Customer.deleted_at.is_(None))
            .group_by(Customer.organization_id)
        )
    ).all()

    org_metrics = []
    your_stats = {"customer_count": 0, "avg_churn_probability": None, "avg_mrr": 0.0, "avg_tenure": 0.0}
    for org_id, cnt, avg_p, avg_mrr, avg_ten in agg_rows:
        item = {
            "customer_count": int(cnt),
            "avg_churn_probability": round(float(avg_p), 4) if avg_p is not None else 0.0,
            "avg_mrr": round(float(avg_mrr or 0.0), 2),
            "avg_tenure": round(float(avg_ten or 0.0), 1),
        }
        org_metrics.append(item)
        if org_id == ctx.organization.id:
            your_stats = item

    return compute_privacy_preserving_benchmarks(org_metrics, your_stats)


# --- L. Continuous Learning & Outcome Feedback ---
@router.get("/outcomes")
async def list_outcomes(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(OutcomeFeedback)
            .where(OutcomeFeedback.organization_id == ctx.organization.id)
            .order_by(desc(OutcomeFeedback.created_at))
            .limit(200)
        )
    ).scalars().all()
    items = [
        {
            "id": str(r.id),
            "customer_id": str(r.customer_id),
            "predicted_probability": r.predicted_probability,
            "recommended_intervention": r.recommended_intervention,
            "actual_intervention": r.actual_intervention,
            "intervention_cost": r.intervention_cost,
            "customer_response": r.customer_response,
            "actual_churned": r.actual_churned,
            "revenue_outcome": r.revenue_outcome,
            "created_at": r.created_at,
        }
        for r in rows
    ]
    return {"summary": summarize_outcome_feedback(items), "items": items}


@router.post("/outcomes", status_code=status.HTTP_201_CREATED)
async def record_outcome_feedback(
    payload: OutcomeCreateRequest,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    cust = await _get_org_customer(db, ctx.organization.id, payload.customer_id)
    fb = OutcomeFeedback(
        organization_id=ctx.organization.id,
        customer_id=cust.id,
        prediction_id=payload.prediction_id,
        predicted_probability=cust.latest_churn_probability,
        recommended_intervention=payload.recommended_intervention,
        actual_intervention=payload.actual_intervention,
        intervention_cost=payload.intervention_cost,
        customer_response=payload.customer_response,
        actual_churned=payload.actual_churned,
        revenue_outcome=payload.revenue_outcome,
    )
    cust.observed_churn = payload.actual_churned
    cust.retention_status = "churned" if payload.actual_churned else "retained"
    db.add(fb)
    await db.commit()
    return {"id": str(fb.id), "actual_churned": fb.actual_churned}
