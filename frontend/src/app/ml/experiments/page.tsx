"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ChevronDown, ChevronUp, Play, Sliders } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

const ALGO_OPTIONS = [
  { id: "logistic_regression", label: "Logistic Regression", hint: "Fast, linear, interpretable" },
  { id: "random_forest", label: "Random Forest", hint: "Robust non-linear ensemble" },
  { id: "xgboost", label: "XGBoost", hint: "High-accuracy gradient boosting" },
];

const PIPELINE_PRESETS = [
  {
    id: "balanced",
    name: "Balanced Enterprise",
    desc: "Compares all 3 models with 3-fold CV",
    algorithms: ["logistic_regression", "random_forest", "xgboost"],
    cvFolds: 3,
    nEstimators: 150,
    maxDepth: 6,
    learningRate: 0.08,
    regC: 1.0,
  },
  {
    id: "fast",
    name: "Fast Baseline",
    desc: "Quick Logistic Regression baseline",
    algorithms: ["logistic_regression"],
    cvFolds: 3,
    nEstimators: 100,
    maxDepth: 4,
    learningRate: 0.1,
    regC: 1.0,
  },
  {
    id: "high_accuracy",
    name: "Deep Ensemble",
    desc: "Tuned Random Forest + XGBoost (5-fold CV)",
    algorithms: ["random_forest", "xgboost"],
    cvFolds: 5,
    nEstimators: 250,
    maxDepth: 8,
    learningRate: 0.05,
    regC: 1.0,
  },
];

export default function ExperimentsPage() {
  const qc = useQueryClient();
  const [selectedDv, setSelectedDv] = useState("");
  const [activePreset, setActivePreset] = useState("balanced");
  const [algorithms, setAlgorithms] = useState<string[]>([
    "logistic_regression",
    "random_forest",
    "xgboost",
  ]);
  const [cvFolds, setCvFolds] = useState(3);
  const [randomSeed, setRandomSeed] = useState(42);
  const [nEstimators, setNEstimators] = useState(150);
  const [maxDepth, setMaxDepth] = useState(6);
  const [learningRate, setLearningRate] = useState(0.08);
  const [regC, setRegC] = useState(1.0);
  const [showGuide, setShowGuide] = useState(false);
  const [hideFailed, setHideFailed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const datasets = useQuery({
    queryKey: ["datasets"],
    queryFn: () => apiFetch<any[]>("/datasets"),
  });

  const experiments = useQuery({
    queryKey: ["experiments"],
    queryFn: () => apiFetch<any[]>("/ml/experiments"),
  });

  const trainMutation = useMutation({
    mutationFn: (datasetVersionId: string) =>
      apiFetch<any>("/ml/train", {
        method: "POST",
        body: JSON.stringify({
          dataset_version_id: datasetVersionId,
          algorithms,
          random_seed: randomSeed,
          cv_folds: cvFolds,
          hyperparameters: {
            n_estimators: nEstimators,
            max_depth: maxDepth,
            learning_rate: learningRate,
            C: regC,
          },
        }),
      }),
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["experiments"] });
      qc.invalidateQueries({ queryKey: ["models"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Training failed"),
  });

  const applyPreset = (presetId: string) => {
    const p = PIPELINE_PRESETS.find((x) => x.id === presetId);
    if (!p) return;
    setActivePreset(p.id);
    setAlgorithms(p.algorithms);
    setCvFolds(p.cvFolds);
    setNEstimators(p.nEstimators);
    setMaxDepth(p.maxDepth);
    setLearningRate(p.learningRate);
    setRegC(p.regC);
  };

  const toggleAlgo = (id: string) => {
    setActivePreset("custom");
    setAlgorithms((prev) =>
      prev.includes(id) ? prev.filter((a) => a !== id) : [...prev, id]
    );
  };

  const versionOptions = (datasets.data || [])
    .flatMap((d) =>
      (d.versions || []).map((v: any) => {
        const cols: string[] = v.validation_report?.columns || [];
        const hasTarget =
          cols.includes("Churn") ||
          Object.keys(v.validation_report?.class_distribution || {}).length >= 2;
        return {
          id: v.id,
          hasTarget,
          label: `${d.name} (v${v.version_number}, ${v.row_count} rows) — ${
            hasTarget ? "Labeled (Supervised)" : "Unlabeled (Auto-Clustered)"
          }`,
        };
      })
    )
    .sort((a, b) => Number(b.hasTarget) - Number(a.hasTarget));
  const selectedOption = versionOptions.find((o) => o.id === selectedDv);

  return (
    <AppShell
      title="ML Experiments & Pipeline Builder"
      subtitle="Build, customize, and run reproducible churn prediction pipelines"
      actions={
        <Button variant="outline" onClick={() => setShowGuide((v) => !v)}>
          <BookOpen className="h-4 w-4" />
          {showGuide ? "Hide Guide" : "How to Create Pipeline"}
          {showGuide ? (
            <ChevronUp className="h-3.5 w-3.5" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" />
          )}
        </Button>
      }
    >
      {error && <ErrorBanner message={error} />}

      {showGuide && (
        <Card className="p-5 space-y-3 border-primary/30 bg-primary/5 text-sm">
          <h2 className="font-semibold">How to Create Your Own ML Pipeline</h2>
          <div className="grid gap-4 md:grid-cols-3 text-xs text-muted-foreground">
            <div className="space-y-1">
              <p className="font-semibold text-foreground">1. Choose Your Dataset</p>
              <p>
                Pick any dataset with 20+ rows. Labeled datasets (with a{" "}
                <code>Churn</code> column) use supervised training; unlabeled datasets
                automatically use KMeans risk clustering.
              </p>
            </div>
            <div className="space-y-1">
              <p className="font-semibold text-foreground">2. Pick Preset or Customize</p>
              <p>
                Start with a one-click preset (Balanced, Fast, Deep Ensemble) or toggle
                algorithms and tune CV folds, tree depth, learning rate, and regularization.
              </p>
            </div>
            <div className="space-y-1">
              <p className="font-semibold text-foreground">3. Approve & Promote</p>
              <p>
                After training completes, open <strong>Model Registry</strong> to compare
                ROC-AUC / PR-AUC / F1, approve the best candidate, and promote it to
                Production.
              </p>
            </div>
          </div>
        </Card>
      )}

      <Card className="p-6 space-y-6">
        {datasets.isError && <ErrorBanner message={(datasets.error as Error).message} />}

        {!datasets.isLoading && versionOptions.length === 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-dashed border-border p-4 text-sm">
            <p className="text-muted-foreground">
              No datasets found. Upload a CSV or generate a synthetic dataset first.
            </p>
            <Link href="/datasets">
              <Button variant="outline">Go to Datasets</Button>
            </Link>
          </div>
        ) : (
          <>
            {/* Step 1: Dataset */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Step 1 • Select Dataset Version
                </label>
                {selectedOption && (
                  <Badge variant={selectedOption.hasTarget ? "success" : "info"}>
                    {selectedOption.hasTarget ? "Supervised" : "Auto-Clustered"}
                  </Badge>
                )}
              </div>
              <select
                value={selectedDv}
                onChange={(e) => setSelectedDv(e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-3 py-2.5 text-sm"
              >
                <option value="">
                  {datasets.isLoading
                    ? "Loading datasets..."
                    : "Choose a dataset version (20+ rows)..."}
                </option>
                {versionOptions.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
              {selectedOption && !selectedOption.hasTarget && (
                <p className="text-xs text-blue-700 dark:text-blue-300">
                  No <code>Churn</code> column detected — ChurnIQ will clean this dataset and
                  apply Scikit-learn KMeans risk clustering automatically.
                </p>
              )}
            </div>

            {/* Step 2: Presets & Algorithms */}
            <div className="space-y-3 border-t border-border pt-4">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Step 2 • Choose Preset or Algorithms
                </label>
                <span className="text-xs text-muted-foreground flex items-center gap-1">
                  <Sliders className="h-3.5 w-3.5" />
                  {activePreset === "custom" ? "Custom Configuration" : "Preset Active"}
                </span>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                {PIPELINE_PRESETS.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => applyPreset(p.id)}
                    className={`rounded-lg border p-3 text-left transition ${
                      activePreset === p.id
                        ? "border-primary bg-primary/5"
                        : "border-border hover:bg-muted/40"
                    }`}
                  >
                    <p className="text-sm font-semibold">{p.name}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">{p.desc}</p>
                  </button>
                ))}
              </div>

              <div className="grid gap-3 sm:grid-cols-3 pt-1">
                {ALGO_OPTIONS.map((algo) => {
                  const checked = algorithms.includes(algo.id);
                  return (
                    <label
                      key={algo.id}
                      className={`flex items-start gap-2.5 rounded-lg border p-3 cursor-pointer transition ${
                        checked ? "border-primary/50 bg-muted/30" : "border-border"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleAlgo(algo.id)}
                        className="mt-0.5"
                      />
                      <div>
                        <p className="text-sm font-medium">{algo.label}</p>
                        <p className="text-xs text-muted-foreground">{algo.hint}</p>
                      </div>
                    </label>
                  );
                })}
              </div>
            </div>

            {/* Step 3: Hyperparameters & Run */}
            <div className="space-y-3 border-t border-border pt-4">
              <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Step 3 • Tune Hyperparameters & Launch
              </label>

              <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6 text-xs">
                <div>
                  <label className="block text-muted-foreground mb-1">CV Folds (2–10)</label>
                  <input
                    type="number"
                    min={2}
                    max={10}
                    value={cvFolds}
                    onChange={(e) => {
                      setActivePreset("custom");
                      setCvFolds(Number(e.target.value));
                    }}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-muted-foreground mb-1">Random Seed</label>
                  <input
                    type="number"
                    value={randomSeed}
                    onChange={(e) => setRandomSeed(Number(e.target.value))}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-muted-foreground mb-1">Trees (RF/XGB)</label>
                  <input
                    type="number"
                    min={20}
                    max={500}
                    step={10}
                    value={nEstimators}
                    onChange={(e) => {
                      setActivePreset("custom");
                      setNEstimators(Number(e.target.value));
                    }}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-muted-foreground mb-1">Max Depth</label>
                  <input
                    type="number"
                    min={2}
                    max={20}
                    value={maxDepth}
                    onChange={(e) => {
                      setActivePreset("custom");
                      setMaxDepth(Number(e.target.value));
                    }}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-muted-foreground mb-1">XGB Learning Rate</label>
                  <input
                    type="number"
                    min={0.01}
                    max={0.5}
                    step={0.01}
                    value={learningRate}
                    onChange={(e) => {
                      setActivePreset("custom");
                      setLearningRate(Number(e.target.value));
                    }}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-muted-foreground mb-1">LogReg C</label>
                  <input
                    type="number"
                    min={0.01}
                    max={10}
                    step={0.1}
                    value={regC}
                    onChange={(e) => {
                      setActivePreset("custom");
                      setRegC(Number(e.target.value));
                    }}
                    className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>

              <div className="pt-2">
                <Button
                  disabled={!selectedDv || algorithms.length === 0}
                  loading={trainMutation.isPending}
                  onClick={() => trainMutation.mutate(selectedDv)}
                >
                  {!trainMutation.isPending && <Play className="h-4 w-4" />}
                  {trainMutation.isPending
                    ? `Training ${algorithms.length} Model(s)...`
                    : "Train Custom Pipeline"}
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      {experiments.isLoading ? (
        <Skeleton className="h-48" />
      ) : experiments.data && experiments.data.length > 0 ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Training Run History</h2>
            <label className="inline-flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
              <input
                type="checkbox"
                checked={hideFailed}
                onChange={(e) => setHideFailed(e.target.checked)}
              />
              Hide failed runs
            </label>
          </div>
          {experiments.data
            .filter((run) => !hideFailed || run.status !== "failed")
            .map((run) => (
              <Card key={run.id} className="p-5 space-y-2">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-sm">Run {run.id.slice(0, 8)}</p>
                    <p className="text-xs text-muted-foreground">
                      Trigger: {run.trigger_type} • Seed: {run.random_seed} •{" "}
                      {new Date(run.created_at).toLocaleString()}
                    </p>
                  </div>
                  <Badge
                    variant={
                      run.status === "completed"
                        ? "success"
                        : run.status === "failed"
                        ? "danger"
                        : "info"
                    }
                  >
                    {run.status}
                  </Badge>
                </div>
                {run.comparison_summary?.recommended_candidate && (
                  <p className="text-xs text-muted-foreground">
                    Top Candidate:{" "}
                    <span className="font-semibold text-foreground">
                      {run.comparison_summary.recommended_candidate}
                    </span>
                  </p>
                )}
                {run.error_message && <ErrorBanner message={run.error_message} />}
              </Card>
            ))}
        </div>
      ) : (
        <EmptyState
          title="No training runs yet"
          description="Select a dataset version above to train and evaluate candidate models."
        />
      )}
    </AppShell>
  );
}
