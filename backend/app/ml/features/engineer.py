"""Leak-free feature engineering for customer churn prediction."""

from typing import List

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

from app.ml.validation.validator import normalize_dataframe_columns

ADDON_SERVICE_COLUMNS = [
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
]

DROP_LEAKAGE_AND_ID_COLUMNS = [
    "customerID",
    "customer_id",
    "external_customer_id",
    "Churn",
    "churn",
    "observed_churn",
    "latest_churn_probability",
    "risk_category",
    "health_score",
    "risk_score",
]


class ChurnFeatureEngineer(BaseEstimator, TransformerMixin):
    """Deterministic, leak-free feature engineering transformer.

    All engineered features rely strictly on pre-prediction subscription,
    billing, and service-usage attributes.
    """

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = normalize_dataframe_columns(X)

        # Ensure core numeric columns exist and are numeric
        for col, default in [("tenure", 0.0), ("MonthlyCharges", 0.0), ("TotalCharges", 0.0)]:
            if col not in df.columns:
                df[col] = default
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # Engineered billing & tenure ratios
        tenure_vals = df["tenure"].fillna(0.0)
        monthly_vals = df["MonthlyCharges"].fillna(0.0)
        total_vals = df["TotalCharges"].fillna(0.0)
        safe_tenure = np.maximum(tenure_vals, 1.0)

        df["tenure_years"] = tenure_vals / 12.0
        df["is_early_tenure"] = (tenure_vals <= 6).astype(int)
        df["is_long_tenure"] = (tenure_vals >= 24).astype(int)
        df["avg_monthly_spend"] = np.where(
            df["TotalCharges"].notna(),
            total_vals / safe_tenure,
            monthly_vals,
        )
        df["charge_to_avg_ratio"] = monthly_vals / (df["avg_monthly_spend"] + 1.0)
        df["total_charge_growth"] = total_vals - (monthly_vals * tenure_vals)

        # Service engagement count
        service_count = np.zeros(len(df), dtype=float)
        for col in ADDON_SERVICE_COLUMNS:
            if col in df.columns:
                service_count += (df[col].astype(str) == "Yes").astype(float)
        df["active_addon_services"] = service_count
        df["charges_per_service"] = monthly_vals / (service_count + 1.0)

        # Risk indicator flags & domain interactions
        df["is_month_to_month"] = (
            (df["Contract"].astype(str) == "Month-to-month").astype(int)
            if "Contract" in df.columns
            else 0
        )
        df["is_electronic_check"] = (
            (df["PaymentMethod"].astype(str) == "Electronic check").astype(int)
            if "PaymentMethod" in df.columns
            else 0
        )
        df["is_fiber_optic"] = (
            (df["InternetService"].astype(str) == "Fiber optic").astype(int)
            if "InternetService" in df.columns
            else 0
        )
        df["is_paperless"] = (
            (df["PaperlessBilling"].astype(str) == "Yes").astype(int)
            if "PaperlessBilling" in df.columns
            else 0
        )
        partner_yes = (
            (df["Partner"].astype(str) == "Yes")
            if "Partner" in df.columns
            else pd.Series(False, index=df.index)
        )
        dependents_yes = (
            (df["Dependents"].astype(str) == "Yes")
            if "Dependents" in df.columns
            else pd.Series(False, index=df.index)
        )
        df["has_family_ties"] = (partner_yes | dependents_yes).astype(int)
        df["has_support_or_security"] = (
            (
                (df["TechSupport"].astype(str) == "Yes")
                | (df["OnlineSecurity"].astype(str) == "Yes")
            ).astype(int)
            if "TechSupport" in df.columns and "OnlineSecurity" in df.columns
            else 0
        )
        df["high_risk_combo"] = (
            (df["is_month_to_month"] == 1)
            & (df["is_fiber_optic"] == 1)
            & (tenure_vals <= 12)
        ).astype(int)

        # Optional engagement / payment delay indicators when present
        if "support_tickets_count" in df.columns:
            tickets = pd.to_numeric(df["support_tickets_count"], errors="coerce").fillna(0.0)
            df["support_tickets_count"] = tickets
            df["support_ticket_rate"] = tickets / safe_tenure
        if "payment_delays_count" in df.columns:
            delays = pd.to_numeric(df["payment_delays_count"], errors="coerce").fillna(0.0)
            df["payment_delays_count"] = delays
            df["payment_delay_rate"] = delays / safe_tenure

        # Drop IDs and target/leakage columns
        cols_to_drop: List[str] = [c for c in DROP_LEAKAGE_AND_ID_COLUMNS if c in df.columns]
        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)

        return df
