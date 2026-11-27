"use client";

import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { EChartsBox } from "@/components/echarts-box";
import { Badge, Button, Card, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function MLOpsObservabilityPage() {
  const qc = useQueryClient();

  const models = useQuery({
    queryKey: ["models"],
    queryFn: () => apiFetch<any[]>("/ml/models"),
  });

  const realtime = useQuery({
    queryKey: ["realtime-snapshot"],
    queryFn: () => apiFetch<any>("/realtime/snapshot"),
    refetchInterval: 10_000,
  });

  const rollbackMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/ml/models/${id}/rollback`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["models"] });
      qc.invalidateQueries({ queryKey: ["realtime-snapshot"] });
    },
  });

  const prodModel =
    (models.data || []).find((m) => m.stage === "Production") ||
    (models.data || [])[0];

  const thresholdOption = prodModel?.metrics?.threshold_curve?.length
    ? {
        tooltip: { trigger: "axis" },
        legend: { data: ["Precision", "Recall", "F1"] },
        xAxis: {
          type: "category",
          data: prodModel.metrics.threshold_curve.map((p: any) => p.threshold),
        },
        yAxis: { type: "value", min: 0, max: 1 },
        series: [
          {
            name: "Precision",
            type: "line",
            smooth: true,
            data: prodModel.metrics.threshold_curve.map((p: any) => p.precision),
          },
          {
            name: "Recall",
            type: "line",
            smooth: true,
            data: prodModel.metrics.threshold_curve.map((p: any) => p.recall),
          },
          {
            name: "F1",
            type: "line",
            smooth: true,
            data: prodModel.metrics.threshold_curve.map((p: any) => p.f1),
          },
        ],
      }
    : null;

  const calibrationOption = prodModel?.metrics?.calibration_curve?.length
    ? {
        tooltip: { trigger: "axis" },
        xAxis: { type: "value", name: "Mean Predicted", min: 0, max: 1 },
        yAxis: { type: "value", name: "Observed Positive", min: 0, max: 1 },
        series: [
          {
            name: "Calibration",
            type: "line",
            smooth: true,
            data: prodModel.metrics.calibration_curve.map((c: any) => [
              c.mean_predicted,
              c.fraction_positive,
            ]),
          },
          {
            name: "Perfect",
            type: "line",
            lineStyle: { type: "dashed" },
            data: [
              [0, 0],
              [1, 1],
            ],
          },
        ],
      }
    : null;

  const cm = prodModel?.metrics?.confusion_matrix;
  const cmOption = cm
    ? {
        tooltip: { position: "top" },
        xAxis: { type: "category", data: ["Pred Retained", "Pred Churned"] },
        yAxis: { type: "category", data: ["Actual Churned", "Actual Retained"] },
        visualMap: { min: 0, max: Math.max(cm.tn, cm.fp, cm.fn, cm.tp, 1), show: false },
        series: [
          {
            type: "heatmap",
            label: { show: true },
            data: [
              [0, 1, cm.tn],
              [1, 1, cm.fp],
              [0, 0, cm.fn],
              [1, 0, cm.tp],
            ],
          },
        ],
      }
    : null;

  return (
    <AppShell
      title="MLOps Observability Center"
      subtitle="Live system telemetry, calibration curves, confusion matrix, and safe model rollback"
    >
      {realtime.isLoading ? (
        <Skeleton className="h-28" />
      ) : (
        <div className="grid gap-4 sm:grid-cols-3">
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">System Health (Live)</p>
            <Badge variant="success">{realtime.data?.system_health || "healthy"}</Badge>
            <p className="mt-2 text-xs text-muted-foreground">
              Updated {realtime.data?.timestamp ? new Date(realtime.data.timestamp).toLocaleTimeString() : "—"}
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Production Model</p>
            <p className="mt-1 text-sm font-semibold">
              {prodModel ? `${prodModel.name} (${prodModel.version})` : "None"}
            </p>
            <p className="text-xs text-muted-foreground">
              ROC-AUC: {prodModel?.metrics?.roc_auc ?? "—"} • Brier: {prodModel?.metrics?.brier_score ?? "—"}
            </p>
          </Card>
          <Card className="p-5">
            <p className="text-xs text-muted-foreground">Recent Training Jobs</p>
            <p className="mt-1 text-2xl font-semibold">
              {realtime.data?.recent_training_jobs?.length ?? 0}
            </p>
          </Card>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <EChartsBox
          title="Threshold Optimization Curve"
          subtitle="Precision, Recall, and F1 across decision thresholds"
          ariaLabel="Threshold Optimization Curve"
          option={thresholdOption}
          loading={models.isLoading}
        />
        <EChartsBox
          title="Model Calibration Curve"
          subtitle="Predicted probability vs observed positive fraction"
          ariaLabel="Model Calibration Curve"
          option={calibrationOption}
          loading={models.isLoading}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <EChartsBox
          title="Test-Set Confusion Matrix"
          subtitle="True vs Predicted counts on held-out test split"
          ariaLabel="Test-Set Confusion Matrix"
          option={cmOption}
          loading={models.isLoading}
        />

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Model Rollback (Approved Versions)</h2>
          <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
            {(models.data || [])
              .filter((m) => m.approval_status === "approved")
              .map((m) => (
                <div key={m.id} className="flex items-center justify-between rounded border border-border p-3">
                  <div>
                    <p className="font-semibold">
                      {m.name} ({m.version})
                    </p>
                    <p className="text-muted-foreground">
                      Stage: {m.stage} • ROC-AUC: {m.metrics?.roc_auc ?? "—"}
                    </p>
                  </div>
                  {m.stage !== "Production" && (
                    <Button
                      variant="outline"
                      loading={rollbackMutation.isPending}
                      onClick={() => rollbackMutation.mutate(m.id)}
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Rollback
                    </Button>
                  )}
                </div>
              ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
