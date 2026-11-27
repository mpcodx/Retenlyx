"""Causal AI & Uplift Modeling: Propensity Score, S-Learner, T-Learner, X-Learner, CATE."""

from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split


def _prob_positive(model: RandomForestClassifier, X_input: np.ndarray) -> np.ndarray:
    """Safely extract P(y=1) even if an arm only observed a single outcome class."""
    probs = model.predict_proba(X_input)
    classes = list(model.classes_)
    if 1 in classes:
        return probs[:, classes.index(1)]
    return np.zeros(len(X_input), dtype=float)


def _qini_auuc(y_outcome: np.ndarray, treatment: np.ndarray, uplift_scores: np.ndarray) -> float:
    """Compute simplified Area Under Uplift Curve (AUUC) across deciles."""
    order = np.argsort(-uplift_scores)
    y_sorted = y_outcome[order]
    t_sorted = treatment[order]
    n = len(y_sorted)
    if n < 10:
        return 0.0

    auuc = 0.0
    for k in range(1, 11):
        end = max(1, int(n * (k / 10.0)))
        yk = y_sorted[:end]
        tk = t_sorted[:end]
        n_t = max(int((tk == 1).sum()), 1)
        n_c = max(int((tk == 0).sum()), 1)
        rate_t = float(yk[tk == 1].sum()) / n_t if (tk == 1).any() else 0.0
        rate_c = float(yk[tk == 0].sum()) / n_c if (tk == 0).any() else 0.0
        auuc += (rate_t - rate_c) * (end / n)
    return round(auuc / 10.0, 4)


def run_uplift_modeling(
    X: np.ndarray,
    treatment: np.ndarray,
    y_retained: np.ndarray,
    learner: str = "t_learner",
    seed: int = 42,
) -> Dict[str, Any]:
    """Estimate Conditional Average Treatment Effect (CATE) using S/T/X-Learner.

    y_retained: 1 = customer retained, 0 = customer churned.
    Positive CATE means treatment increases retention probability.
    """
    if len(X) < 30 or len(np.unique(treatment)) < 2:
        raise ValueError("Uplift modeling requires >= 30 samples with both treatment and control groups.")

    X_tr, X_te, t_tr, t_te, y_tr, y_te = train_test_split(
        X, treatment, y_retained, test_size=0.3, stratify=treatment, random_state=seed
    )

    # Propensity score estimation P(T=1|X)
    prop_model = LogisticRegression(max_iter=500, random_state=seed)
    prop_model.fit(X_tr, t_tr)
    prop_scores = np.clip(prop_model.predict_proba(X_te)[:, 1], 0.05, 0.95)

    if learner == "s_learner":
        Xt_tr = np.column_stack([X_tr, t_tr])
        model = RandomForestClassifier(n_estimators=80, max_depth=6, random_state=seed)
        model.fit(Xt_tr, y_tr)
        p1 = _prob_positive(model, np.column_stack([X_te, np.ones(len(X_te))]))
        p0 = _prob_positive(model, np.column_stack([X_te, np.zeros(len(X_te))]))
        cate = p1 - p0

    elif learner == "x_learner":
        # Stage 1: outcome models for control & treatment
        m0 = RandomForestClassifier(n_estimators=80, max_depth=6, random_state=seed)
        m1 = RandomForestClassifier(n_estimators=80, max_depth=6, random_state=seed)
        m0.fit(X_tr[t_tr == 0], y_tr[t_tr == 0])
        m1.fit(X_tr[t_tr == 1], y_tr[t_tr == 1])

        # Stage 2: imputed treatment effects
        d1 = y_tr[t_tr == 1] - _prob_positive(m0, X_tr[t_tr == 1])
        d0 = _prob_positive(m1, X_tr[t_tr == 0]) - y_tr[t_tr == 0]

        tau1 = RandomForestRegressor(n_estimators=60, max_depth=5, random_state=seed).fit(
            X_tr[t_tr == 1], d1
        )
        tau0 = RandomForestRegressor(n_estimators=60, max_depth=5, random_state=seed).fit(
            X_tr[t_tr == 0], d0
        )
        cate = prop_scores * tau0.predict(X_te) + (1.0 - prop_scores) * tau1.predict(X_te)

    else:
        # T-Learner (default)
        learner = "t_learner"
        m0 = RandomForestClassifier(n_estimators=80, max_depth=6, random_state=seed)
        m1 = RandomForestClassifier(n_estimators=80, max_depth=6, random_state=seed)
        m0.fit(X_tr[t_tr == 0], y_tr[t_tr == 0])
        m1.fit(X_tr[t_tr == 1], y_tr[t_tr == 1])
        cate = _prob_positive(m1, X_te) - _prob_positive(m0, X_te)

    # Policy evaluation: treat top 30% by CATE vs treat all
    top_30_mask = cate >= np.percentile(cate, 70)
    treated_in_top = (t_te == 1) & top_30_mask
    control_in_top = (t_te == 0) & top_30_mask
    policy_lift = 0.0
    if treated_in_top.any() and control_in_top.any():
        policy_lift = round(
            float(y_te[treated_in_top].mean() - y_te[control_in_top].mean()), 4
        )

    persuadables = int((cate > 0.05).sum())
    sure_things_or_lost = int(((cate >= -0.05) & (cate <= 0.05)).sum())
    do_not_disturb = int((cate < -0.05).sum())

    return {
        "learner": learner,
        "test_samples": int(len(X_te)),
        "ate_estimate": round(float(np.mean(cate)), 4),
        "cate_std": round(float(np.std(cate)), 4),
        "auuc_score": _qini_auuc(y_te, t_te, cate),
        "top_30_policy_lift": policy_lift,
        "mean_propensity_score": round(float(np.mean(prop_scores)), 4),
        "segments": {
            "persuadables": persuadables,
            "neutral": sure_things_or_lost,
            "do_not_disturb": do_not_disturb,
        },
        "cate_preview": [round(float(v), 4) for v in cate[:20]],
        "causal_notice": (
            "Uplift (CATE) estimates incremental treatment effect on retention, distinct from "
            "raw churn probability. Validated randomized or propensity-balanced data is required."
        ),
    }
