# ChurnIQ — Advanced Intelligence Expansion Architecture

## Modules Implemented (A–M)
1. **Retention What-If Simulator** (`services/simulator.py`, `/intelligence/simulator`): Evaluates 7 intervention scenarios with uncertainty intervals, dynamic discount costs, and net incremental value. Distinguishes heuristic simulation from experimentally validated causal effects.
2. **Causal AI & Uplift Modeling** (`ml/causal/uplift.py`, `/intelligence/causal`): Propensity Score estimation, S-Learner, T-Learner, X-Learner, CATE estimation, AUUC score, and Persuadables/Do-Not-Disturb segmentation.
3. **Revenue Leak Intelligence** (`services/revenue.py`, `/intelligence/revenue`): Separates historical confirmed churned MRR, predicted MRR/ARR at risk, CLV, concentration risk, expansion candidates, and experimentally measured incremental ROI.
4. **Customer Digital Twin & Voice of Customer** (`services/digital_twin.py`, `/intelligence/digital-twin`): Chronological provenance-preserving event timeline + VoC sentiment, topic, complaint, competitor, and cancellation-intent extraction with deletion controls.
5. **Autonomous Retention Agents** (`services/agents.py`, `/intelligence/agents`): 6 specialized agents (`risk_analyst`, `revenue_analyst`, `customer_research`, `retention_strategist`, `campaign_drafting`, `outcome_evaluation`) with restricted tool specs, idempotency keys, latency/cost telemetry, and mandatory human approval before external actions.
6. **Retention Budget Optimizer** (`services/optimizer.py`, `/intelligence/budget`): MILP (`scipy.optimize.milp`) constrained allocation across budget, capacity, uplift, and customer value.
7. **Churn Root Cause Discovery** (`services/root_cause.py`, `/intelligence/root-cause`): Segment & VoC driver analysis clearly tagging `observed_outcome` vs `predicted_correlation`.
8. **Retention Experiment Lab** (`services/experiments.py`, `/intelligence/experiments`): Sample size planner, A/B & multi-arm tracking, two-proportion z-test, 95% confidence intervals, and incremental lift.
9. **Customer Intelligence Graph** (`services/graph.py`, `/intelligence/graph`): Replaceable relational graph layer connecting Customer → Subscription → Payment → VoC → ChurnSignal → Recommendation → Action → Outcome.
10. **Privacy-Preserving Benchmarking** (`services/benchmarking.py`, `/intelligence/benchmarks`): Minimum cohort k-anonymity (`>= 3` orgs, `>= 25` customers) suppressing benchmarks when thresholds are not met.
11. **Continuous Learning & Outcome Feedback** (`services/outcomes.py`, `/intelligence/outcomes`): Tracks verified outcomes, calibration gap, and intervention ROI without label leakage.

## Known Limitations
- VoC extraction uses deterministic keyword/pattern rules; LLM integration can be plugged into `analyze_customer_communication` behind configuration.
- Causal uplift on observational data without randomized experiment assignments is subject to unobserved confounding; randomized Experiment Lab assignments are recommended before policy rollout.
- Federated learning across external nodes is left as a future extension; current benchmarking uses single-cluster k-anonymous SQL aggregation.
