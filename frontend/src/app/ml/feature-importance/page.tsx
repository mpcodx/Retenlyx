"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/app-shell";
import { Card, DisclaimerBanner, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function FeatureImportancePage() {
  const featImp = useQuery({
    queryKey: ["analytics", "feature-importance"],
    queryFn: () =>
      apiFetch<{
        algorithm: string | null;
        stage: string | null;
        features: Array<{ feature: string; importance: number }>;
      }>("/analytics/feature-importance"),
  });

  return (
    <AppShell
      title="Global Feature Importance"
      subtitle="Model-wide drivers ranked by normalized importance"
    >
      <DisclaimerBanner text="Global feature importance reflects statistical contribution to model predictions, not proven causal impact." />

      {featImp.isLoading ? (
        <Skeleton className="h-80" />
      ) : featImp.data && featImp.data.features.length > 0 ? (
        <Card className="p-5 space-y-4">
          <div className="flex justify-between text-sm">
            <span className="font-semibold">Top 15 Predictors</span>
            <span className="text-muted-foreground">
              {featImp.data.algorithm} ({featImp.data.stage})
            </span>
          </div>
          <div className="h-96">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={featImp.data.features.slice(0, 15)}
                layout="vertical"
                margin={{ left: 100 }}
              >
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis type="number" />
                <YAxis dataKey="feature" type="category" width={160} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="importance" fill="#2563eb" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      ) : (
        <EmptyState
          title="No feature importance available"
          description="Train a model first to inspect global feature importance."
        />
      )}
    </AppShell>
  );
}
