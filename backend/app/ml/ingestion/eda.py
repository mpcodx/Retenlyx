"""Exploratory Data Analysis (EDA) summary generator for churn datasets."""

from typing import Any, Dict, List

import pandas as pd

from app.ml.validation.validator import normalize_dataframe_columns


def _churn_rate_by_group(df: pd.DataFrame, group_col: str) -> List[Dict[str, Any]]:
    """Compute customer count and churn rate grouped by a categorical column."""
    if group_col not in df.columns or "_churn_num" not in df.columns:
        return []
    grouped = (
        df.groupby(group_col, dropna=False)["_churn_num"]
        .agg(count="count", churned="sum", churn_rate="mean")
        .reset_index()
    )
    return [
        {
            "group": str(row[group_col]),
            "count": int(row["count"]),
            "churned": int(row["churned"]) if pd.notna(row["churned"]) else 0,
            "churn_rate": round(float(row["churn_rate"]), 4)
            if pd.notna(row["churn_rate"])
            else 0.0,
        }
        for _, row in grouped.iterrows()
    ]


def generate_eda_summary(df: pd.DataFrame) -> Dict[str, Any]:
    """Generate structured EDA statistics for dashboard & data quality views."""
    norm_df = normalize_dataframe_columns(df)

    has_target = "Churn" in norm_df.columns
    if has_target:
        norm_df["_churn_num"] = (
            norm_df["Churn"]
            .astype(str)
            .str.strip()
            .str.lower()
            .isin(["yes", "1", "true"])
            .astype(int)
        )

    # Numeric statistics
    numeric_cols = [
        c
        for c in norm_df.select_dtypes(include=["number"]).columns
        if c != "_churn_num"
    ]
    numeric_stats: Dict[str, Dict[str, float]] = {}
    for col in numeric_cols:
        s = norm_df[col].dropna()
        if len(s) > 0:
            numeric_stats[col] = {
                "mean": round(float(s.mean()), 4),
                "std": round(float(s.std(ddof=0)), 4),
                "min": round(float(s.min()), 4),
                "p25": round(float(s.quantile(0.25)), 4),
                "median": round(float(s.median()), 4),
                "p75": round(float(s.quantile(0.75)), 4),
                "max": round(float(s.max()), 4),
            }

    # Categorical distributions (top 10 per column)
    cat_cols = [
        c
        for c in norm_df.select_dtypes(include=["object", "category"]).columns
        if c not in {"customerID", "Churn"}
    ]
    categorical_distributions: Dict[str, Dict[str, int]] = {}
    for col in cat_cols:
        vc = norm_df[col].fillna("Missing").astype(str).value_counts().head(10)
        categorical_distributions[col] = {str(k): int(v) for k, v in vc.items()}

    # Correlations with churn
    correlations: Dict[str, float] = {}
    if has_target and numeric_cols:
        corr_series = norm_df[numeric_cols + ["_churn_num"]].corr()["_churn_num"].drop("_churn_num")
        correlations = {
            str(k): round(float(v), 4)
            for k, v in corr_series.dropna().items()
        }

    # Segmented churn rates
    churn_by_contract = _churn_rate_by_group(norm_df, "Contract")
    churn_by_payment = _churn_rate_by_group(norm_df, "PaymentMethod")

    churn_by_tenure: List[Dict[str, Any]] = []
    if has_target and "tenure" in norm_df.columns:
        norm_df["_tenure_bucket"] = pd.cut(
            norm_df["tenure"].fillna(0),
            bins=[-1, 12, 24, 48, 1000],
            labels=["0-12m", "13-24m", "25-48m", "49m+"],
        )
        churn_by_tenure = _churn_rate_by_group(norm_df, "_tenure_bucket")

    churn_by_charges: List[Dict[str, Any]] = []
    if has_target and "MonthlyCharges" in norm_df.columns:
        norm_df["_charges_bucket"] = pd.cut(
            norm_df["MonthlyCharges"].fillna(0),
            bins=[-1, 35, 70, 10000],
            labels=["Low (<$35)", "Medium ($35-$70)", "High (>$70)"],
        )
        churn_by_charges = _churn_rate_by_group(norm_df, "_charges_bucket")

    churn_distribution = {}
    if has_target:
        churned = int(norm_df["_churn_num"].sum())
        retained = int(len(norm_df) - churned)
        churn_distribution = {
            "churned": churned,
            "retained": retained,
            "churn_rate": round(churned / max(len(norm_df), 1), 4),
        }

    return {
        "total_customers": int(len(norm_df)),
        "churn_distribution": churn_distribution,
        "numeric_stats": numeric_stats,
        "categorical_distributions": categorical_distributions,
        "correlations_with_churn": correlations,
        "churn_by_contract": churn_by_contract,
        "churn_by_payment_method": churn_by_payment,
        "churn_by_tenure": churn_by_tenure,
        "churn_by_monthly_charges": churn_by_charges,
    }
