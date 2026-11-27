# ChurnIQ — Custom ML Pipeline Guide

## Creating Your Own Pipeline in the UI
1. Open **Datasets** (`http://localhost:3001/datasets`) and upload any CSV (even raw/headerless or semicolon/tab-delimited files — ChurnIQ cleans them automatically).
2. Open **ML Experiments & Pipeline Builder** (`http://localhost:3001/ml/experiments`).
3. **Step 1 — Select Dataset Version**:
   - **Labeled (Supervised)**: Datasets containing a `Churn` (or `churned`, `cancelled`, `exited`, `target`) column.
   - **Unlabeled (Auto-Clustered)**: Datasets with 20+ rows and no `Churn` column; ChurnIQ uses Scikit-learn `KMeans(n_clusters=2)` to discover high-risk vs. normal behavioral clusters.
4. **Step 2 — Choose Preset or Algorithms**:
   - Pick a preset (**Balanced Enterprise**, **Fast Baseline**, **Deep Ensemble**) or check any combination of `Logistic Regression`, `Random Forest`, and `XGBoost`.
5. **Step 3 — Tune Hyperparameters & Launch**:
   - Configure **CV Folds** (`2–10`), **Random Seed**, **Trees (`n_estimators`)**, **Max Depth**, **XGB Learning Rate**, and **LogReg `C`**.
   - Click **Train Custom Pipeline**.
6. **Approve & Promote**:
   - Open **Model Registry** (`http://localhost:3001/ml/registry`) to inspect ROC-AUC, PR-AUC, and F1, then **Approve** and **Promote to Prod**.

## Creating a Custom Pipeline via API
```bash
curl -X POST http://localhost:8001/api/v1/ml/train \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_version_id": "<DATASET_VERSION_UUID>",
    "algorithms": ["random_forest", "xgboost"],
    "random_seed": 42,
    "cv_folds": 5,
    "hyperparameters": {
      "n_estimators": 250,
      "max_depth": 8,
      "learning_rate": 0.05,
      "C": 1.0
    }
  }'
```
