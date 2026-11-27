"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function ExperimentLabPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("Q4 Loyalty Discount A/B Test");
  const [hypothesis, setHypothesis] = useState(
    "A 15% 12-month contract discount increases retention by >= 8% for high-risk month-to-month customers."
  );
  const [selectedExpId, setSelectedExpId] = useState<string | null>(null);

  const samplePlan = useQuery({
    queryKey: ["exp-sample-size"],
    queryFn: () => apiFetch<any>("/intelligence/experiments/sample-size?baseline_rate=0.75&mde=0.08"),
  });

  const experiments = useQuery({
    queryKey: ["intel-experiments"],
    queryFn: () => apiFetch<any[]>("/intelligence/experiments"),
  });

  const expResults = useQuery({
    queryKey: ["intel-exp-results", selectedExpId],
    enabled: !!selectedExpId,
    queryFn: () => apiFetch<any>(`/intelligence/experiments/${selectedExpId}/results`),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch("/intelligence/experiments", {
        method: "POST",
        body: JSON.stringify({ name, hypothesis }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["intel-experiments"] }),
  });

  return (
    <AppShell
      title="Retention Experiment Lab"
      subtitle="Design randomized A/B tests, plan sample sizes, and verify statistical significance"
    >
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Sample Size Planner (80% Power)</h2>
          <p className="text-2xl font-semibold">
            {samplePlan.data?.per_arm_sample_size ?? "—"} <span className="text-xs font-normal">per arm</span>
          </p>
          <p className="text-xs text-muted-foreground">
            Total needed: {samplePlan.data?.total_sample_size ?? "—"} (to detect +8% lift from 75% baseline).
          </p>
        </Card>

        <Card className="p-5 space-y-3 lg:col-span-2">
          <h2 className="text-sm font-semibold">Create A/B Experiment</h2>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <textarea
            rows={2}
            value={hypothesis}
            onChange={(e) => setHypothesis(e.target.value)}
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs"
          />
          <Button loading={createMutation.isPending} onClick={() => createMutation.mutate()}>
            <FlaskConical className="h-4 w-4" />
            Launch Experiment
          </Button>
        </Card>
      </div>

      {experiments.isLoading ? (
        <Skeleton className="h-40" />
      ) : experiments.data && experiments.data.length > 0 ? (
        <div className="space-y-3">
          {experiments.data.map((exp) => (
            <Card key={exp.id} className="p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <p className="font-semibold text-sm">{exp.name}</p>
                  <Badge variant="info">{exp.status}</Badge>
                </div>
                <p className="text-xs text-muted-foreground mt-1">{exp.hypothesis}</p>
              </div>
              <Button variant="outline" onClick={() => setSelectedExpId(exp.id)}>
                View Results
              </Button>
            </Card>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No experiments yet"
          description="Create an A/B experiment above to track statistically significant retention lift."
        />
      )}

      {expResults.data && (
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Experiment Statistical Results</h2>
          <p className="text-xs text-muted-foreground">{expResults.data.scientific_notice}</p>
          <div className="grid gap-3 sm:grid-cols-2">
            {expResults.data.arms.map((a: any) => (
              <div key={a.arm_name} className="rounded-lg border border-border p-3 text-xs space-y-1">
                <div className="flex justify-between">
                  <span className="font-semibold">{a.arm_name}</span>
                  <Badge variant={a.statistically_significant ? "success" : "neutral"}>
                    {a.evidence_status}
                  </Badge>
                </div>
                <p>
                  Assigned: {a.assigned} • Observed: {a.observed_outcomes} • Retention Rate:{" "}
                  {a.retention_rate != null ? `${(a.retention_rate * 100).toFixed(1)}%` : "—"}
                </p>
                {a.p_value != null && <p>p-value: {a.p_value} • Lift: {a.incremental_lift}</p>}
              </div>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
