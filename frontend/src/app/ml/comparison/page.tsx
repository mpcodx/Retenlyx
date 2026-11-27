"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/app-shell";
import { Card, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function ModelComparisonPage() {
  const models = useQuery({
    queryKey: ["models"],
    queryFn: () => apiFetch<any[]>("/ml/models"),
  });

  const chartData = (models.data || []).slice(0, 6).map((m) => ({
    name: `${m.algorithm} (${m.version.slice(-4)})`,
    ROC_AUC: m.metrics?.roc_auc || 0,
    PR_AUC: m.metrics?.pr_auc || 0,
    F1: m.metrics?.f1_score || 0,
  }));

  return (
    <AppShell
      title="Model Comparison"
      subtitle="Compare ROC-AUC, PR-AUC, F1, and calibration across trained candidates"
    >
      {models.isLoading ? (
        <Skeleton className="h-72" />
      ) : chartData.length > 0 ? (
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold">Evaluation Metrics Comparison</h2>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="ROC_AUC" fill="#2563eb" />
                <Bar dataKey="PR_AUC" fill="#0f766e" />
                <Bar dataKey="F1" fill="#d97706" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      ) : (
        <EmptyState
          title="No models to compare"
          description="Train models in ML Experiments to compare evaluation metrics."
        />
      )}
    </AppShell>
  );
}
