# ChurnIQ — Data Visualization Specification

## Engines
- **Apache ECharts** (`echarts-box.tsx`): Primary engine for interactive time-series (`dataZoom`), confusion matrix heatmaps, threshold optimization curves, calibration curves, and global feature importance. Supports PNG export, fullscreen mode, light/dark theme sync, and `ResizeObserver`.
- **Recharts**: Used for lightweight bar charts in EDA, Model Comparison, What-If Simulator, and Drift Monitoring.

## Data Integrity Rules
- Every chart reads directly from authenticated `/api/v1/*` backend endpoints.
- Every chart handles `loading` (`Skeleton`), `error` (`ErrorBanner`), and `empty` (`EmptyState`) states.
- Correlation/predicted metrics are explicitly separated from observed historical churn and verified experimental outcomes.
