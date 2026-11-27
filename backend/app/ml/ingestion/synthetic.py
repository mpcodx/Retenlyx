"""Synthetic Telco-compatible dataset generator for development and testing."""

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd


def generate_synthetic_telco_dataset(
    n_samples: int = 1000,
    seed: int = 42,
    output_path: Optional[Path] = None,
) -> pd.DataFrame:
    """Generate a synthetic Telco-compatible churn dataset.

    NOTE: Synthetic data is strictly for development, testing, and pipeline
    verification. Never treat synthetic records as real business data.
    """
    rng = np.random.default_rng(seed)

    customer_ids = [f"SYNTH-{i:06d}" for i in range(1, n_samples + 1)]
    gender = rng.choice(["Male", "Female"], size=n_samples)
    senior_citizen = rng.choice([0, 1], size=n_samples, p=[0.84, 0.16])
    partner = rng.choice(["Yes", "No"], size=n_samples, p=[0.48, 0.52])
    dependents = rng.choice(["Yes", "No"], size=n_samples, p=[0.30, 0.70])
    tenure = rng.integers(0, 73, size=n_samples)

    phone_service = rng.choice(["Yes", "No"], size=n_samples, p=[0.90, 0.10])
    multiple_lines = np.where(
        phone_service == "No",
        "No phone service",
        rng.choice(["Yes", "No"], size=n_samples, p=[0.45, 0.55]),
    )
    internet_service = rng.choice(
        ["Fiber optic", "DSL", "No"], size=n_samples, p=[0.44, 0.34, 0.22]
    )

    def _addon(p_yes: float = 0.35) -> np.ndarray:
        return np.where(
            internet_service == "No",
            "No internet service",
            rng.choice(["Yes", "No"], size=n_samples, p=[p_yes, 1.0 - p_yes]),
        )

    online_security = _addon(0.32)
    online_backup = _addon(0.38)
    device_protection = _addon(0.36)
    tech_support = _addon(0.30)
    streaming_tv = _addon(0.42)
    streaming_movies = _addon(0.42)

    contract = rng.choice(
        ["Month-to-month", "One year", "Two year"],
        size=n_samples,
        p=[0.55, 0.21, 0.24],
    )
    paperless_billing = rng.choice(["Yes", "No"], size=n_samples, p=[0.59, 0.41])
    payment_method = rng.choice(
        [
            "Electronic check",
            "Mailed check",
            "Bank transfer (automatic)",
            "Credit card (automatic)",
        ],
        size=n_samples,
        p=[0.34, 0.23, 0.22, 0.21],
    )

    base_charge = np.where(
        internet_service == "Fiber optic",
        75.0,
        np.where(internet_service == "DSL", 48.0, 22.0),
    )
    addon_boost = (
        (online_security == "Yes").astype(float) * 6.0
        + (online_backup == "Yes").astype(float) * 5.0
        + (device_protection == "Yes").astype(float) * 5.0
        + (tech_support == "Yes").astype(float) * 7.0
        + (streaming_tv == "Yes").astype(float) * 10.0
        + (streaming_movies == "Yes").astype(float) * 10.0
    )
    monthly_charges = np.round(
        np.clip(base_charge + addon_boost + rng.normal(0, 6.0, n_samples), 18.0, 125.0),
        2,
    )
    total_charges = np.round(
        np.maximum(monthly_charges * np.maximum(tenure, 1) + rng.normal(0, 25.0, n_samples), 0.0),
        2,
    )

    # Realistic logistic churn propensity for meaningful ML signal
    logit = (
        -1.2
        + 1.35 * (contract == "Month-to-month").astype(float)
        - 0.85 * (contract == "Two year").astype(float)
        + 0.75 * (internet_service == "Fiber optic").astype(float)
        + 0.55 * (payment_method == "Electronic check").astype(float)
        - 0.038 * tenure
        + 0.015 * (monthly_charges - 50.0)
        - 0.45 * (tech_support == "Yes").astype(float)
        - 0.40 * (online_security == "Yes").astype(float)
        + 0.25 * senior_citizen
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    churn_binary = rng.binomial(1, prob)
    churn = np.where(churn_binary == 1, "Yes", "No")

    df = pd.DataFrame(
        {
            "customerID": customer_ids,
            "gender": gender,
            "SeniorCitizen": senior_citizen,
            "Partner": partner,
            "Dependents": dependents,
            "tenure": tenure,
            "PhoneService": phone_service,
            "MultipleLines": multiple_lines,
            "InternetService": internet_service,
            "OnlineSecurity": online_security,
            "OnlineBackup": online_backup,
            "DeviceProtection": device_protection,
            "TechSupport": tech_support,
            "StreamingTV": streaming_tv,
            "StreamingMovies": streaming_movies,
            "Contract": contract,
            "PaperlessBilling": paperless_billing,
            "PaymentMethod": payment_method,
            "MonthlyCharges": monthly_charges,
            "TotalCharges": total_charges,
            "Churn": churn,
        }
    )

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False)

    return df
