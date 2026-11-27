"""Dataset validation engine for Telco-compatible customer churn datasets."""

from typing import Any, Dict, List, Optional

import pandas as pd

REQUIRED_FEATURE_COLUMNS = [
    "tenure",
    "MonthlyCharges",
    "TotalCharges",
    "Contract",
    "PaymentMethod",
    "InternetService",
]

EXPECTED_CATEGORIES: Dict[str, List[str]] = {
    "Contract": ["Month-to-month", "One year", "Two year"],
    "InternetService": ["DSL", "Fiber optic", "No"],
    "PaymentMethod": [
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    ],
    "gender": ["Male", "Female"],
}

COLUMN_ALIASES = {
    "customer_id": "customerID",
    "external_customer_id": "customerID",
    "senior_citizen": "SeniorCitizen",
    "phone_service": "PhoneService",
    "multiple_lines": "MultipleLines",
    "internet_service": "InternetService",
    "online_security": "OnlineSecurity",
    "online_backup": "OnlineBackup",
    "device_protection": "DeviceProtection",
    "tech_support": "TechSupport",
    "streaming_tv": "StreamingTV",
    "streaming_movies": "StreamingMovies",
    "contract": "Contract",
    "paperless_billing": "PaperlessBilling",
    "payment_method": "PaymentMethod",
    "monthly_charges": "MonthlyCharges",
    "total_charges": "TotalCharges",
    "churn": "Churn",
    "observed_churn": "Churn",
}


def normalize_dataframe_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize snake_case or alias column names to canonical Telco schema names."""
    renamed = {}
    for col in df.columns:
        lower = col.strip()
        if lower in COLUMN_ALIASES:
            renamed[col] = COLUMN_ALIASES[lower]
    out = df.rename(columns=renamed).copy()
    if "TotalCharges" in out.columns:
        out["TotalCharges"] = pd.to_numeric(out["TotalCharges"], errors="coerce")
    if "MonthlyCharges" in out.columns:
        out["MonthlyCharges"] = pd.to_numeric(out["MonthlyCharges"], errors="coerce")
    if "tenure" in out.columns:
        out["tenure"] = pd.to_numeric(out["tenure"], errors="coerce")
    return out


def validate_churn_dataset(
    df: pd.DataFrame,
    require_target: bool = True,
) -> Dict[str, Any]:
    """Validate schema, types, missing values, duplicates, categories, and class balance."""
    norm_df = normalize_dataframe_columns(df)
    errors: List[str] = []
    warnings: List[str] = []

    if norm_df.empty:
        errors.append("Dataset contains zero rows.")

    feature_cols = [c for c in norm_df.columns if c not in {"customerID", "Churn"}]
    missing_required = [c for c in REQUIRED_FEATURE_COLUMNS if c not in norm_df.columns]
    if missing_required:
        if len(feature_cols) >= 1:
            warnings.append(
                f"Using custom schema (standard Telco columns not found: {', '.join(missing_required)})."
            )
        else:
            errors.append(f"Missing required columns: {', '.join(missing_required)}")

    if require_target and "Churn" not in norm_df.columns:
        errors.append("Missing target column 'Churn' (required for training datasets).")

    # Missing value analysis
    missing_summary: Dict[str, Dict[str, Any]] = {}
    total_rows = max(len(norm_df), 1)
    for col in norm_df.columns:
        null_count = int(norm_df[col].isna().sum())
        if null_count > 0:
            pct = round((null_count / total_rows) * 100, 2)
            missing_summary[col] = {"count": null_count, "percentage": pct}
            if pct > 30.0:
                warnings.append(f"Column '{col}' has {pct}% missing values.")

    # Duplicate checks
    duplicate_rows = int(norm_df.duplicated().sum())
    duplicate_ids = 0
    if "customerID" in norm_df.columns:
        duplicate_ids = int(norm_df["customerID"].duplicated().sum())
        if duplicate_ids > 0:
            warnings.append(f"Found {duplicate_ids} duplicate customerID values.")
    if duplicate_rows > 0:
        warnings.append(f"Found {duplicate_rows} exact duplicate rows.")

    # Numeric range checks
    for num_col in ["tenure", "MonthlyCharges", "TotalCharges"]:
        if num_col in norm_df.columns:
            neg_count = int((norm_df[num_col].dropna() < 0).sum())
            if neg_count > 0:
                errors.append(f"Column '{num_col}' contains {neg_count} negative values.")

    # Category checks
    invalid_categories: Dict[str, List[str]] = {}
    for cat_col, allowed in EXPECTED_CATEGORIES.items():
        if cat_col in norm_df.columns:
            observed = set(norm_df[cat_col].dropna().astype(str).unique())
            unexpected = sorted(list(observed - set(allowed)))
            if unexpected:
                invalid_categories[cat_col] = unexpected
                warnings.append(
                    f"Column '{cat_col}' has unexpected categories: {', '.join(unexpected)}"
                )

    # Target distribution
    class_distribution: Dict[str, int] = {}
    if "Churn" in norm_df.columns:
        target_series = norm_df["Churn"].dropna().astype(str).str.strip()
        counts = target_series.value_counts().to_dict()
        class_distribution = {str(k): int(v) for k, v in counts.items()}
        if len(class_distribution) < 2:
            errors.append("Target column 'Churn' must contain at least 2 classes.")
        else:
            min_class = min(class_distribution.values())
            if min_class / total_rows < 0.05:
                warnings.append(
                    "Severe class imbalance detected (minority class < 5% of rows)."
                )

    status = "failed" if errors else ("warning" if warnings else "passed")

    return {
        "status": status,
        "row_count": int(len(norm_df)),
        "column_count": int(len(norm_df.columns)),
        "columns": list(norm_df.columns),
        "errors": errors,
        "warnings": warnings,
        "missing_values": missing_summary,
        "duplicate_rows": duplicate_rows,
        "duplicate_customer_ids": duplicate_ids,
        "invalid_categories": invalid_categories,
        "class_distribution": class_distribution,
        "schema_compatible": len(feature_cols) >= 1 and len(errors) == 0,
    }
