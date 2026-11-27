# ChurnIQ — Model Training

## Supported Algorithms
1. **Logistic Regression**: `class_weight="balanced"`, `max_iter=1000`.
2. **Random Forest**: `n_estimators=150`, `max_depth=10`, `class_weight="balanced_subsample"`.
3. **XGBoost**: `n_estimators=150`, `max_depth=4`, `learning_rate=0.08`, `scale_pos_weight` derived from training class ratio.

## Reproducibility & Selection
- Fixed `random_seed` (default `42`) propagated to `train_test_split`, `StratifiedKFold`, and estimators.
- Stratified cross-validation (`cv_folds`, default `3`) computes `cv_roc_auc`.
- Models are ranked by a composite of `0.40 * PR_AUC + 0.35 * ROC_AUC + 0.25 * F1`, never accuracy alone.
- Only the top-ranked model enters `Candidate` stage; promotion to `Production` requires explicit human approval.
