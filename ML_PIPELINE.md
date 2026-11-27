# ChurnIQ — Machine Learning Pipeline

```mermaid
flowchart LR
    Ingest["1. Ingestion (CSV / Postgres / Synthetic)"] --> Validate["2. Schema & Quality Validation"]
    Validate --> EDA["3. EDA & Segmentation"]
    EDA --> Split["4. Stratified Split (70/15/15)"]
    Split --> FE["5. Leak-Free Feature Engineering"]
    FE --> Prep["6. ColumnTransformer (Train-Fitted)"]
    Prep --> Train["7. LR / RF / XGBoost + CV"]
    Train --> Eval["8. Evaluation & Threshold Opt"]
    Eval --> Registry["9. MLflow + Artifact Store"]
    Registry --> Predict["10. Calibrated Inference + SHAP + Rules"]
```

- **Leakage Prevention**: ID columns and post-outcome fields (`customerID`, `Churn`, `observed_churn`, `latest_churn_probability`) are dropped in `ChurnFeatureEngineer`.
- **Train-Only Fitting**: `SimpleImputer`, `StandardScaler`, and `OneHotEncoder(handle_unknown="ignore")` are fitted exclusively on the training split.
