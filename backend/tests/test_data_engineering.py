"""Tests for Phase 2 Data Engineering: synthetic generation, validation, EDA, features, preprocessing."""

import pandas as pd

from app.ml.features.engineer import ChurnFeatureEngineer
from app.ml.ingestion.cleaner import read_and_clean_raw_csv
from app.ml.ingestion.eda import generate_eda_summary
from app.ml.ingestion.loader import load_csv_dataset
from app.ml.ingestion.synthetic import generate_synthetic_telco_dataset
from app.ml.preprocessing.pipeline import build_preprocessing_pipeline
from app.ml.validation.validator import validate_churn_dataset


def test_synthetic_generator_and_csv_loading(tmp_path):
    csv_path = tmp_path / "synth_telco.csv"
    df = generate_synthetic_telco_dataset(n_samples=250, seed=42, output_path=csv_path)
    assert len(df) == 250
    assert "Churn" in df.columns
    assert df["customerID"].str.startswith("SYNTH-").all()

    loaded_df, file_hash = load_csv_dataset(csv_path)
    assert len(loaded_df) == 250
    assert len(file_hash) == 64


def test_validation_passed_and_failed():
    df = generate_synthetic_telco_dataset(n_samples=120, seed=7)
    report = validate_churn_dataset(df, require_target=True)
    assert report["status"] in ("passed", "warning")
    assert report["schema_compatible"] is True
    assert len(report["errors"]) == 0
    assert set(report["class_distribution"].keys()) == {"Yes", "No"}

    bad_df = pd.DataFrame({"foo": [1, 2], "tenure": [-5, 10]})
    bad_report = validate_churn_dataset(bad_df, require_target=True)
    assert bad_report["status"] == "failed"
    assert bad_report["schema_compatible"] is False
    assert len(bad_report["errors"]) >= 2


def test_eda_summary_generation():
    df = generate_synthetic_telco_dataset(n_samples=200, seed=11)
    eda = generate_eda_summary(df)
    assert eda["total_customers"] == 200
    assert "churn_rate" in eda["churn_distribution"]
    assert len(eda["churn_by_contract"]) == 3
    assert len(eda["churn_by_tenure"]) > 0
    assert "tenure" in eda["numeric_stats"]


def test_leak_free_feature_engineering_and_preprocessing():
    df = generate_synthetic_telco_dataset(n_samples=150, seed=99)
    engineer = ChurnFeatureEngineer()
    engineered = engineer.transform(df)
    assert "customerID" not in engineered.columns
    assert "Churn" not in engineered.columns
    assert "avg_monthly_spend" in engineered.columns
    assert "active_addon_services" in engineered.columns

    prep = build_preprocessing_pipeline(df)
    X_train = prep.fit_transform(df.iloc[:100])
    X_test = prep.transform(df.iloc[100:])
    assert X_train.shape[0] == 100
    assert X_test.shape[0] == 50
    assert X_train.shape[1] == X_test.shape[1]


def test_messy_headerless_csv_cleaning():
    # Semicolon-delimited, no header row, extra spaces, NA token, duplicate row
    raw_csv = (
        "C-01;Female;0;Yes;No;5;Yes;No;Fiber optic;No;No;No;No;Yes;Yes;Month-to-month;Yes;Electronic check;85.5;NA;Yes\n"
        "C-01;Female;0;Yes;No;5;Yes;No;Fiber optic;No;No;No;No;Yes;Yes;Month-to-month;Yes;Electronic check;85.5;NA;Yes\n"
        "C-02 ; Male ; 1 ; No ; No ; 24 ; Yes ; Yes ; DSL ; Yes ; Yes ; No ; Yes ; No ; No ; Two year ; No ; Bank transfer (automatic) ; 62.0 ; 1488.0 ; No\n"
    ).encode("utf-8")

    cleaned_df, report = read_and_clean_raw_csv(raw_csv)
    assert report["header_inferred"] is True
    assert report["duplicates_removed"] == 1
    assert len(cleaned_df) == 2
    assert "Contract" in cleaned_df.columns
    assert cleaned_df.loc[0, "TotalCharges"] == 427.5

