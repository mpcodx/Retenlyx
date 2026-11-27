"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, DisclaimerBanner, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function OutcomesAndBenchmarksPage() {
  const qc = useQueryClient();
  const [custId, setCustId] = useState("");
  const [intervention, setIntervention] = useState("12-month loyalty discount");
  const [cost, setCost] = useState(45);
  const [revenue, setRevenue] = useState(900);
  const [churned, setChurned] = useState(false);

  const customers = useQuery({
    queryKey: ["customers-outcomes"],
    queryFn: () => apiFetch<{ items: any[] }>("/customers?page_size=50"),
  });

  const outcomes = useQuery({
    queryKey: ["intel-outcomes"],
    queryFn: () => apiFetch<any>("/intelligence/outcomes"),
  });

  const benchmarks = useQuery({
    queryKey: ["intel-benchmarks"],
    queryFn: () => apiFetch<any>("/intelligence/benchmarks"),
  });

  const recordMutation = useMutation({
    mutationFn: () =>
      apiFetch("/intelligence/outcomes", {
        method: "POST",
        body: JSON.stringify({
          customer_id: custId,
          actual_intervention: intervention,
          intervention_cost: cost,
          revenue_outcome: revenue,
          actual_churned: churned,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["intel-outcomes"] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
    },
  });

  return (
    <AppShell
      title="Outcome & ROI Tracking + Benchmarking"
      subtitle="Verified retention outcomes, calibration feedback, and privacy-preserving benchmarks"
    >
      <DisclaimerBanner text="Feedback datasets are built strictly from verified observed outcomes. Cross-organization benchmarks are suppressed unless k-anonymity cohort thresholds are met." />

      {outcomes.isLoading ? (
        <Skeleton className="h-40" />
      ) : (
        <div className="grid gap-4 sm:grid-cols-4">
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Verified Outcomes</p>
            <p className="mt-2 text-2xl font-semibold">
              {outcomes.data?.summary?.total_verified_outcomes ?? 0}
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Observed Retention Rate</p>
            <p className="mt-2 text-2xl font-semibold">
              {outcomes.data?.summary?.observed_retention_rate != null
                ? `${(outcomes.data.summary.observed_retention_rate * 100).toFixed(1)}%`
                : "N/A"}
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Verified Revenue Saved</p>
            <p className="mt-2 text-2xl font-semibold text-emerald-600">
              ${outcomes.data?.summary?.total_verified_revenue ?? 0}
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Calibration Gap</p>
            <p className="mt-2 text-2xl font-semibold">
              {outcomes.data?.summary?.calibration_gap ?? "N/A"}
            </p>
          </Card>
        </div>
      )}

      <Card className="p-5 space-y-4">
        <h2 className="text-sm font-semibold">Record Verified Outcome Feedback</h2>
        <div className="grid gap-3 sm:grid-cols-5 text-xs">
          <select
            value={custId}
            onChange={(e) => setCustId(e.target.value)}
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          >
            <option value="">Customer...</option>
            {(customers.data?.items || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.external_customer_id}
              </option>
            ))}
          </select>
          <input
            value={intervention}
            onChange={(e) => setIntervention(e.target.value)}
            placeholder="Intervention"
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <input
            type="number"
            value={cost}
            onChange={(e) => setCost(Number(e.target.value))}
            placeholder="Cost ($)"
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <input
            type="number"
            value={revenue}
            onChange={(e) => setRevenue(Number(e.target.value))}
            placeholder="Revenue ($)"
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <select
            value={churned ? "churned" : "retained"}
            onChange={(e) => setChurned(e.target.value === "churned")}
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          >
            <option value="retained">Retained</option>
            <option value="churned">Churned</option>
          </select>
        </div>
        <Button
          disabled={!custId}
          loading={recordMutation.isPending}
          onClick={() => recordMutation.mutate()}
        >
          Save Verified Outcome
        </Button>
      </Card>

      <Card className="p-5 space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Privacy-Preserving Industry Benchmarks</h2>
          <Badge variant={benchmarks.data?.cohort_available ? "success" : "warning"}>
            {benchmarks.data?.cohort_available ? "Cohort Active" : "Cohort Suppressed (Privacy)"}
          </Badge>
        </div>
        <p className="text-xs text-muted-foreground">{benchmarks.data?.privacy_notice}</p>
      </Card>
    </AppShell>
  );
}
