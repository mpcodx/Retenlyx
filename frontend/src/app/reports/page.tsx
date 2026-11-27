"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileBarChart } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

function downloadFile(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function downloadReportCsv(rep: any) {
  const p = rep.payload || {};
  const rows = [
    ["Metric", "Value"],
    ["Report Title", rep.title],
    ["Report Type", rep.report_type],
    ["Generated At", rep.created_at],
    ["Total Customers", p.total_customers ?? 0],
    ["High Risk Customers", p.high_risk_customers ?? 0],
    ["Medium Risk Customers", p.medium_risk_customers ?? 0],
    ["Low Risk Customers", p.low_risk_customers ?? 0],
    ["Total Predictions", p.total_predictions ?? 0],
    [
      "Average Churn Probability",
      p.average_churn_probability != null
        ? `${(p.average_churn_probability * 100).toFixed(1)}%`
        : "N/A",
    ],
    [
      "Observed Churn Rate",
      p.observed_churn_rate != null ? `${(p.observed_churn_rate * 100).toFixed(1)}%` : "N/A",
    ],
    ["Pending Retention Actions", p.pending_recommendations ?? 0],
    ["Accepted Retention Actions", p.accepted_recommendations ?? 0],
    ["Registered Models", p.registered_models ?? 0],
    ["Production Model", p.production_model?.name ?? "None"],
    ["Production ROC-AUC", p.production_model?.roc_auc ?? "N/A"],
  ];
  const csv = rows
    .map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","))
    .join("\n");
  downloadFile(
    `${rep.title.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.csv`,
    csv,
    "text/csv;charset=utf-8;"
  );
}

export default function ReportsPage() {
  const qc = useQueryClient();
  const [title, setTitle] = useState("Weekly Churn Executive Snapshot");
  const [reportType, setReportType] = useState("executive_summary");

  const reports = useQuery({
    queryKey: ["reports"],
    queryFn: () => apiFetch<any[]>("/admin/reports"),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch("/admin/reports", {
        method: "POST",
        body: JSON.stringify({ title, report_type: reportType }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reports"] }),
  });

  return (
    <AppShell
      title="Reports"
      subtitle="Generate, inspect, and export executive churn and model governance snapshots"
    >
      <Card className="p-5 flex flex-wrap items-center gap-3">
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Report Title"
          className="flex-1 min-w-[220px] rounded-lg border border-border bg-background px-3 py-2 text-sm"
        />
        <select
          value={reportType}
          onChange={(e) => setReportType(e.target.value)}
          className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
        >
          <option value="executive_summary">Executive Summary</option>
          <option value="risk_audit">Risk Audit</option>
          <option value="model_governance">Model Governance</option>
        </select>
        <Button
          onClick={() => createMutation.mutate()}
          loading={createMutation.isPending}
          disabled={!title.trim()}
        >
          {!createMutation.isPending && <FileBarChart className="h-4 w-4" />}
          {createMutation.isPending ? "Generating..." : "Generate Report"}
        </Button>
      </Card>

      {reports.isLoading ? (
        <Skeleton className="h-48" />
      ) : reports.data && reports.data.length > 0 ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {reports.data.map((rep) => {
            const p = rep.payload || {};
            return (
              <Card key={rep.id} className="p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-sm">{rep.title}</h3>
                    <p className="text-xs text-muted-foreground">
                      {new Date(rep.created_at).toLocaleString()}
                    </p>
                  </div>
                  <Badge variant="info">{rep.report_type}</Badge>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs border-t border-border pt-3">
                  <div>
                    <p className="text-muted-foreground">Customers</p>
                    <p className="font-semibold text-sm">{p.total_customers ?? 0}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">High / Med / Low</p>
                    <p className="font-semibold text-sm">
                      <span className="text-rose-600">{p.high_risk_customers ?? 0}</span> /{" "}
                      <span className="text-amber-600">{p.medium_risk_customers ?? 0}</span> /{" "}
                      <span className="text-emerald-600">{p.low_risk_customers ?? 0}</span>
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Total Predictions</p>
                    <p className="font-semibold text-sm">{p.total_predictions ?? 0}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Avg Churn Prob</p>
                    <p className="font-semibold text-sm">
                      {p.average_churn_probability != null
                        ? `${(p.average_churn_probability * 100).toFixed(1)}%`
                        : "N/A"}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Retention Actions</p>
                    <p className="font-semibold text-sm">
                      {p.pending_recommendations ?? 0} pending •{" "}
                      {p.accepted_recommendations ?? 0} accepted
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Production Model</p>
                    <p className="font-semibold text-sm">
                      {p.production_model
                        ? `${p.production_model.name} (AUC ${p.production_model.roc_auc ?? "—"})`
                        : `${p.registered_models ?? 0} registered`}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 border-t border-border pt-3">
                  <Button variant="outline" onClick={() => downloadReportCsv(rep)}>
                    <Download className="h-3.5 w-3.5" />
                    Download CSV
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() =>
                      downloadFile(
                        `${rep.title.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.json`,
                        JSON.stringify(rep, null, 2),
                        "application/json"
                      )
                    }
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download JSON
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <EmptyState
          title="No reports generated yet"
          description="Click Generate Report above to snapshot current organization KPIs."
        />
      )}
    </AppShell>
  );
}
