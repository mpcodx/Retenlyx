"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/app-shell";
import {
  Badge,
  Button,
  Card,
  DisclaimerBanner,
  EmptyState,
  Skeleton,
} from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function ModelMonitoringPage() {
  const health = useQuery({
    queryKey: ["monitoring", "health"],
    queryFn: () => apiFetch<any>("/monitoring/model-health"),
  });

  const drift = useQuery({
    queryKey: ["monitoring", "drift"],
    queryFn: () => apiFetch<any>("/monitoring/data-drift"),
  });

  const perf = useQuery({
    queryKey: ["monitoring", "performance"],
    queryFn: () => apiFetch<any>("/monitoring/performance"),
  });

  const numericEntries = Object.entries(drift.data?.numeric_drift || {}).map(
    ([feature, stats]: [string, any]) => ({
      feature,
      ...stats,
    })
  );

  const categoricalEntries = Object.entries(drift.data?.categorical_drift || {}).map(
    ([feature, stats]: [string, any]) => ({
      feature,
      ...stats,
    })
  );

  const driftBadgeVariant =
    drift.data?.status === "drift_detected"
      ? "danger"
      : drift.data?.status === "healthy"
      ? "success"
      : "warning";

  return (
    <AppShell
      title="Model Monitoring & Drift"
      subtitle="Track production model health, input feature drift (PSI/KS), and ground-truth performance"
      actions={
        <Button
          variant="outline"
          loading={health.isFetching || drift.isFetching}
          onClick={() => {
            health.refetch();
            drift.refetch();
            perf.refetch();
          }}
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </Button>
      }
    >
      <DisclaimerBanner text="Retraining is never triggered blindly on drift alone; new candidate models must pass minimum sample size, validation, and human approval gates." />

      {health.isLoading || drift.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Card className="p-5 space-y-2">
              <p className="text-xs text-muted-foreground">Model Health Status</p>
              <Badge
                variant={
                  health.data?.status === "healthy"
                    ? "success"
                    : health.data?.status === "warning"
                    ? "warning"
                    : "neutral"
                }
              >
                {health.data?.status || "unknown"}
              </Badge>
              <p className="text-sm font-medium">
                {health.data?.active_model
                  ? `${health.data.active_model.name} (${health.data.active_model.stage})`
                  : "No active model"}
              </p>
              <p className="text-xs text-muted-foreground">
                {health.data?.recent_predictions_count ?? 0} recent predictions • Mean prob:{" "}
                {health.data?.mean_predicted_probability != null
                  ? `${(health.data.mean_predicted_probability * 100).toFixed(1)}%`
                  : "—"}
              </p>
            </Card>

            <Card className="p-5 space-y-2">
              <p className="text-xs text-muted-foreground">Data Drift Status</p>
              <Badge variant={driftBadgeVariant}>
                {drift.data?.status || "checking"}
              </Badge>
              <p className="text-sm font-medium">
                {drift.data?.drifted_features?.length
                  ? `${drift.data.drifted_features.length} drifted feature(s)`
                  : "No drifted features"}
              </p>
              <p className="text-xs text-muted-foreground">
                {drift.data?.drifted_features?.join(", ") ||
                  (drift.data?.status === "insufficient_data"
                    ? `Need >= 5 scored predictions with features (currently ${drift.data?.sample_size ?? 0})`
                    : "All monitored features within PSI threshold")}
              </p>
            </Card>

            <Card className="p-5 space-y-2">
              <p className="text-xs text-muted-foreground">Observed Ground-Truth Eval</p>
              <p className="text-lg font-semibold">
                {perf.data?.metrics
                  ? `ROC-AUC ${perf.data.metrics.roc_auc}`
                  : "Awaiting Labels"}
              </p>
              <p className="text-xs text-muted-foreground">
                {perf.data?.labeled_count ?? 0} labeled customer outcomes
              </p>
            </Card>
          </div>

          {numericEntries.length > 0 ? (
            <div className="grid gap-6 lg:grid-cols-2">
              <Card className="p-5 space-y-4">
                <h2 className="text-sm font-semibold">
                  Feature Drift (PSI — Threshold {drift.data?.psi_threshold ?? 0.2})
                </h2>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={numericEntries}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="feature" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <ReferenceLine
                        y={drift.data?.psi_threshold ?? 0.2}
                        stroke="#e11d48"
                        strokeDasharray="4 4"
                      />
                      <Bar dataKey="psi" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card className="p-5 space-y-3 overflow-x-auto">
                <h2 className="text-sm font-semibold">Feature Drift Breakdown</h2>
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border text-muted-foreground uppercase">
                    <tr>
                      <th className="py-2 pr-3">Feature</th>
                      <th className="py-2 pr-3">PSI / TVD</th>
                      <th className="py-2 pr-3">Baseline → Current</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {numericEntries.map((row) => (
                      <tr key={row.feature}>
                        <td className="py-2 pr-3 font-medium">{row.feature}</td>
                        <td className="py-2 pr-3">PSI {row.psi}</td>
                        <td className="py-2 pr-3">
                          {row.baseline_mean} → {row.current_mean}
                        </td>
                        <td className="py-2">
                          <Badge variant={row.drifted ? "danger" : "success"}>
                            {row.drifted ? "Drifted" : "Stable"}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                    {categoricalEntries.map((row) => (
                      <tr key={row.feature}>
                        <td className="py-2 pr-3 font-medium">{row.feature}</td>
                        <td className="py-2 pr-3">TVD {row.total_variation_distance}</td>
                        <td className="py-2 pr-3">Categorical</td>
                        <td className="py-2">
                          <Badge variant={row.drifted ? "danger" : "success"}>
                            {row.drifted ? "Drifted" : "Stable"}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </div>
          ) : (
            <EmptyState
              title="No feature drift chart yet"
              description="Run at least 5 single or bulk predictions (e.g. upload telco_drifted_customers.csv in Bulk Prediction) to compute PSI and KS-test drift metrics."
            />
          )}
        </>
      )}
    </AppShell>
  );
}
