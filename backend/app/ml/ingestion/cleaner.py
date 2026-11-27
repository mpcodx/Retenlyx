"""Automatic messy CSV reader and raw data cleaner (delimiter, headerless, whitespace, types)."""

import csv
import io
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

TELCO_21_COLUMNS = [
    "customerID",
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
    "Churn",
]

_MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan", "?", "-"}
_DATA_LIKE_VALUES = {
    "male",
    "female",
    "yes",
    "no",
    "month-to-month",
    "one year",
    "two year",
    "fiber optic",
    "dsl",
    "electronic check",
    "mailed check",
}


def _detect_delimiter(sample_text: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(sample_text[:4096], delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        return ","


def _looks_headerless(columns: List[Any]) -> bool:
    """Heuristic: returns True if parsed column names look like raw data values."""
    for col in columns:
        s = str(col).strip().lower()
        if s in _DATA_LIKE_VALUES:
            return True
        try:
            float(s)
            return True
        except ValueError:
            continue
    return False


_FUZZY_COLUMN_MAP = {
    "customerid": "customerID",
    "customer_id": "customerID",
    "cust_id": "customerID",
    "id": "customerID",
    "user_id": "customerID",
    "tenure": "tenure",
    "tenure_months": "tenure",
    "months_active": "tenure",
    "months": "tenure",
    "monthlycharges": "MonthlyCharges",
    "monthly_charges": "MonthlyCharges",
    "monthly_charge": "MonthlyCharges",
    "monthly_bill": "MonthlyCharges",
    "monthly_fee": "MonthlyCharges",
    "mrr": "MonthlyCharges",
    "totalcharges": "TotalCharges",
    "total_charges": "TotalCharges",
    "total_charge": "TotalCharges",
    "total_paid": "TotalCharges",
    "total_spend": "TotalCharges",
    "ltv": "TotalCharges",
    "contract": "Contract",
    "contract_type": "Contract",
    "plan_type": "Contract",
    "subscription_type": "Contract",
    "paymentmethod": "PaymentMethod",
    "payment_method": "PaymentMethod",
    "payment_type": "PaymentMethod",
    "internetservice": "InternetService",
    "internet_service": "InternetService",
    "service_type": "InternetService",
    "churn": "Churn",
    "churned": "Churn",
    "is_churn": "Churn",
    "is_churned": "Churn",
    "cancelled": "Churn",
    "canceled": "Churn",
    "exited": "Churn",
    "attrition": "Churn",
    "target": "Churn",
    "label": "Churn",
}


def _canonicalize_columns(columns: List[str]) -> List[str]:
    result = []
    seen = set()
    for c in columns:
        clean = str(c).strip()
        key = clean.lower().replace(" ", "_").replace("-", "_")
        mapped = _FUZZY_COLUMN_MAP.get(key, clean)
        if mapped in seen:
            mapped = clean
        seen.add(mapped)
        result.append(mapped)
    return result


def read_and_clean_raw_csv(raw_bytes: bytes) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Read potentially messy/headerless CSV bytes, clean raw data, and return cleaning report."""
    text: str
    encoding_used = "utf-8"
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        encoding_used = "latin-1"
        text = raw_bytes.decode("latin-1")

    delimiter = _detect_delimiter(text)
    df = pd.read_csv(io.StringIO(text), sep=delimiter, skip_blank_lines=True)

    header_inferred = False
    if _looks_headerless(list(df.columns)):
        header_inferred = True
        df = pd.read_csv(
            io.StringIO(text), sep=delimiter, header=None, skip_blank_lines=True
        )
        if df.shape[1] == 21:
            df.columns = TELCO_21_COLUMNS
        elif df.shape[1] == 20:
            df.columns = TELCO_21_COLUMNS[:20]
        else:
            df.columns = [f"col_{i}" for i in range(df.shape[1])]

    initial_rows = len(df)
    df.columns = _canonicalize_columns([str(c).strip() for c in df.columns])

    # If headerless with arbitrary columns and last column is binary Yes/No/0/1, treat last col as Churn
    if header_inferred and "Churn" not in df.columns and df.shape[1] >= 2:
        last_col = df.columns[-1]
        vals = set(df[last_col].dropna().astype(str).str.strip().str.lower().unique())
        if vals.issubset({"yes", "no", "0", "1", "true", "false"}) and len(vals) >= 2:
            df = df.rename(columns={last_col: "Churn"})

    # Strip whitespace & normalize missing tokens on object columns
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].apply(
            lambda v: np.nan
            if (pd.isna(v) or str(v).strip().lower() in _MISSING_TOKENS)
            else str(v).strip()
        )

    # Drop completely empty rows & exact duplicates
    df = df.dropna(how="all")
    before_dedup = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    duplicates_removed = before_dedup - len(df)

    # Coerce key numeric columns
    for num_col in ("tenure", "MonthlyCharges", "TotalCharges", "SeniorCitizen"):
        if num_col in df.columns:
            df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

    if "TotalCharges" in df.columns and "MonthlyCharges" in df.columns and "tenure" in df.columns:
        missing_total = df["TotalCharges"].isna() & df["MonthlyCharges"].notna()
        df.loc[missing_total, "TotalCharges"] = (
            df.loc[missing_total, "MonthlyCharges"]
            * np.maximum(df.loc[missing_total, "tenure"].fillna(1.0), 1.0)
        ).round(2)

    report = {
        "encoding": encoding_used,
        "delimiter": repr(delimiter),
        "header_inferred": header_inferred,
        "initial_rows": int(initial_rows),
        "cleaned_rows": int(len(df)),
        "duplicates_removed": int(duplicates_removed),
    }
    return df, report
