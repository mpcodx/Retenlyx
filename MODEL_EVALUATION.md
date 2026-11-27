# ChurnIQ — Model Evaluation

## Metrics Computed
- **Discrimination**: `roc_auc`, `pr_auc` (Average Precision).
- **Thresholded Classification**: `accuracy`, `precision`, `recall`, `f1_score`, `confusion_matrix` (`tn`, `fp`, `fn`, `tp`), and `classification_report`.
- **Calibration**: `brier_score` and 5-bin `calibration_curve`.

## Threshold Optimization
- Validation probabilities are swept from `0.15` to `0.85` (step `0.05`) to find the F1-maximizing `optimal_threshold`.
- Organizations can override the classification threshold and risk tier cutoffs (`high_risk_threshold`, `medium_risk_threshold`) in Organization Settings.
- Minimum evaluation gate (`roc_auc >= 0.55`) is enforced before a model can be approved.
