"use client";

import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button, Card, DisclaimerBanner, ErrorBanner } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function CausalInsightsPage() {
  const [learner, setLearner] = useState("t_learner");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  const upliftMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/intelligence/causal/uplift", {
        method: "POST",
        body: JSON.stringify({ learner }),
      }),
    onSuccess: (d) => {
      setError(null);
      setResult(d);
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Uplift modeling failed"),
  });

  return (
    <AppShell
      title="Causal AI & Uplift Modeling"
      subtitle="Estimate Conditional Average Treatment Effect (CATE) using S/T/X-Learners"
    >
      <DisclaimerBanner text="Uplift (CATE) measures incremental treatment effectiveness on retention, distinct from raw churn probability." />
      {error && <ErrorBanner message={error} />}

      <Card className="p-5 flex flex-wrap items-center gap-3">
        <select
          value={learner}
          onChange={(e) => setLearner(e.target.value)}
          className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
        >
          <option value="t_learner">T-Learner (Two-Model)</option>
          <option value="s_learner">S-Learner (Single-Model)</option>
          <option value="x_learner">X-Learner (Propensity-Weighted)</option>
        </select>
        <Button loading={upliftMutation.isPending} onClick={() => upliftMutation.mutate()}>
          <Play className="h-4 w-4" />
          Estimate Uplift (CATE)
        </Button>
      </Card>

      {result && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Average Treatment Effect (ATE)</p>
            <p className="mt-2 text-2xl font-semibold">{(result.ate_estimate * 100).toFixed(2)}%</p>
            <p className="text-xs text-muted-foreground">Learner: {result.learner}</p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">AUUC (Uplift Score)</p>
            <p className="mt-2 text-2xl font-semibold">{result.auuc_score}</p>
            <p className="text-xs text-muted-foreground">Top 30% Policy Lift: {result.top_30_policy_lift}</p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Persuadables</p>
            <p className="mt-2 text-2xl font-semibold text-emerald-600">
              {result.segments.persuadables}
            </p>
            <p className="text-xs text-muted-foreground">Positive CATE (&gt; +5%)</p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Do-Not-Disturb</p>
            <p className="mt-2 text-2xl font-semibold text-rose-600">
              {result.segments.do_not_disturb}
            </p>
            <p className="text-xs text-muted-foreground">Negative CATE (&lt; -5%)</p>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
