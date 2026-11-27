"""Scikit-learn ColumnTransformer preprocessing pipeline."""

from typing import List, Tuple

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.features.engineer import ChurnFeatureEngineer


def infer_feature_columns(df_engineered: pd.DataFrame) -> Tuple[List[str], List[str]]:
    """Identify numeric and categorical columns from an engineered DataFrame."""
    numeric_cols = df_engineered.select_dtypes(include=["number", "bool"]).columns.tolist()
    categorical_cols = df_engineered.select_dtypes(
        include=["object", "category", "string"]
    ).columns.tolist()
    return numeric_cols, categorical_cols


def build_preprocessor(numeric_cols: List[str], categorical_cols: List[str]) -> ColumnTransformer:
    """Build a ColumnTransformer handling imputation, scaling, and unknown categories."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "onehot",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_cols),
            ("cat", categorical_transformer, categorical_cols),
        ],
        remainder="drop",
    )


def build_preprocessing_pipeline(sample_df: pd.DataFrame) -> Pipeline:
    """Construct an unfitted preprocessing pipeline (FeatureEngineer + ColumnTransformer)."""
    engineer = ChurnFeatureEngineer()
    engineered = engineer.transform(sample_df.head(50))
    numeric_cols, categorical_cols = infer_feature_columns(engineered)
    preprocessor = build_preprocessor(numeric_cols, categorical_cols)
    return Pipeline(
        steps=[
            ("feature_engineer", engineer),
            ("preprocessor", preprocessor),
        ]
    )
