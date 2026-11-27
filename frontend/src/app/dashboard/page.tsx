"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookmarkPlus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { AnimatedNumber } from "@/components/animated-counter";
import { EChartsBox } from "@/components/echarts-box";
import {
  Button,
  Card,
  DisclaimerBanner,
  ErrorBanner,
  Skeleton,
} from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface OverviewData {
  total_customers: number;
  predicted_high_risk_customers: number;
  observed_churn_rate: number | null;
  observed_churn_sample_size: number;
  average_churn_probability: number | null;
  total_predictions: number;
  pending_recommendations: number;
}

export default function DashboardPage() {
  const qc = useQueryClient();
  const [viewSavedMsg, setViewSavedMsg] = useState<string | null>(null);

  const overview = useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: () => apiFetch<OverviewData>("/analytics/overview"),
  });

  const trends = useQuery({
    queryKey: ["analytics", "trends"],
    queryFn: () =>
      apiFetch<
        Array<{ date: string; predictions: number; high_risk: number; avg_probability: number }>
      >("/analytics/churn-trends"),
  });

  const riskDist = useQuery({
    queryKey: ["analytics", "risk-distribution"],
    queryFn: () =>
      apiFetch<Array<{ risk_category: string; count: number }>>(
        "/analytics/risk-distribution"
      ),
  });

  const featImp = useQuery({
    queryKey: ["analytics", "feature-importance"],
    queryFn: () =>
      apiFetch<{
        algorithm: string | null;
        features: Array<{ feature: string; importance: number }>;
      }>("/analytics/feature-importance"),
  });

  const saveViewMutation = useMutation({
    mutationFn: () =>
      apiFetch("/security/saved-views", {
        method: "POST",
        body: JSON.stringify({
          view_type: "dashboard",
          name: `Executive Snapshot ${new Date().toLocaleTimeString()}`,
          config: { layout: "default" },
        }),
      }),
    onSuccess: () => {
      setViewSavedMsg("Dashboard view saved.");
      qc.invalidateQueries({ queryKey: ["saved-views"] });
    },
  });

  const trendsOption =
    trends.data && trends.data.length > 0
      ? {
          tooltip: { trigger: "axis" },
          legend: { data: ["Total Predictions", "High Risk"] },
          dataZoom: [{ type: "inside" }, { type: "slider", height: 18 }],
          xAxis: { type: "category", data: trends.data.map((d) => d.date) },
          yAxis: { type: "value" },
          series: [
            {
              name: "Total Predictions",
              type: "line",
              smooth: true,
              areaStyle: { opacity: 0.15 },
              data: trends.data.map((d) => d.predictions),
            },
            {
              name: "High Risk",
              type: "line",
              smooth: true,
              itemStyle: { color: "#e11d48" },
              data: trends.data.map((d) => d.high_risk),
            },
          ],
        }
      : null;

  const riskOption =
    riskDist.data && riskDist.data.some((d) => d.count > 0)
      ? {
          tooltip: { trigger: "item" },
          xAxis: { type: "category", data: riskDist.data.map((d) => d.risk_category) },
          yAxis: { type: "value" },
          series: [
            {
              type: "bar",
              data: riskDist.data.map((d) => ({
                value: d.count,
                itemStyle: {
                  color:
                    d.risk_category === "High"
                      ? "#e11d48"
                      : d.risk_category === "Medium"
                      ? "#d97706"
                      : d.risk_category === "Low"
                      ? "#059669"
                      : "#64748b",
                },
              })),
            },
          ],
        }
      : null;

  const featOption =
    featImp.data && featImp.data.features.length > 0
      ? {
          tooltip: { trigger: "axis" },
          grid: { left: 150, right: 20, top: 20, bottom: 30 },
          xAxis: { type: "value" },
          yAxis: {
            type: "category",
            data: featImp.data.features
              .slice(0, 10)
              .map((f) => f.feature)
              .reverse(),
          },
          series: [
            {
              type: "bar",
              itemStyle: { color: "#2563eb" },
              data: featImp.data.features
                .slice(0, 10)
                .map((f) => f.importance)
                .reverse(),
            },
          ],
        }
      : null;

  return (
    <AppShell
      title="Executive Dashboard"
      subtitle="Real-time customer churn risk, observed outcomes, and retention intelligence"
      actions={
        <>
          <Button
            variant="outline"
            loading={saveViewMutation.isPending}
            onClick={() => saveViewMutation.mutate()}
          >
            <BookmarkPlus className="h-4 w-4" />
            Save View
          </Button>
          <Link href="/datasets">
            <Button variant="outline">Upload Dataset</Button>
          </Link>
          <Link href="/predictions">
            <Button>Run Prediction</Button>
          </Link>
        </>
      }
    >
      <DisclaimerBanner text="ChurnIQ separates observed historical churn (confirmed cancellations) from model-estimated churn probability. Predictions represent statistical risk, not guaranteed customer behavior." />

      {viewSavedMsg && (
        <Card className="border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-300">
          {viewSavedMsg}
        </Card>
      )}
      {overview.isError && <ErrorBanner message={(overview.error as Error).message} />}

      {overview.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Card className="p-5">
            <p className="text-xs font-medium text-muted-foreground">Total Customers</p>
            <p className="mt-2 text-2xl font-semibold">
              <AnimatedNumber value={overview.data?.total_customers ?? 0} />
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {overview.data?.total_predictions ?? 0} predictions logged
            </p>
          </Card>

          <Card className="p-5">
            <p className="text-xs font-medium text-muted-foreground">
              Predicted High-Risk Customers
            </p>
            <p className="mt-2 text-2xl font-semibold text-rose-600">
              <AnimatedNumber value={overview.data?.predicted_high_risk_customers ?? 0} />
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Model-estimated high risk tier
            </p>
          </Card>

          <Card className="p-5">
            <p className="text-xs font-medium text-muted-foreground">Observed Churn Rate</p>
            <p className="mt-2 text-2xl font-semibold">
              {overview.data?.observed_churn_rate != null ? (
                <AnimatedNumber
                  value={overview.data.observed_churn_rate * 100}
                  decimals={1}
                  suffix="%"
                />
              ) : (
                "N/A"
              )}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              From {overview.data?.observed_churn_sample_size ?? 0} labeled outcomes
            </p>
          </Card>

          <Card className="p-5">
            <p className="text-xs font-medium text-muted-foreground">Avg Predicted Churn Prob</p>
            <p className="mt-2 text-2xl font-semibold">
              {overview.data?.average_churn_probability != null ? (
                <AnimatedNumber
                  value={overview.data.average_churn_probability * 100}
                  decimals={1}
                  suffix="%"
                />
              ) : (
                "N/A"
              )}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {overview.data?.pending_recommendations ?? 0} pending retention actions
            </p>
          </Card>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <EChartsBox
          title="Predictions & Risk Over Time"
          subtitle="Interactive time-series with zoom/pan and PNG export"
          ariaLabel="Predictions and High Risk Over Time Chart"
          option={trendsOption}
          loading={trends.isLoading}
          emptyTitle="No prediction trends yet"
          emptyDescription="Run single or bulk predictions to populate time-series risk analytics."
        />

        <EChartsBox
          title="Customer Risk Distribution"
          subtitle="Customers segmented by Low, Medium, High, and Unscored tiers"
          ariaLabel="Customer Risk Distribution Chart"
          option={riskOption}
          loading={riskDist.isLoading}
          emptyTitle="No customers scored yet"
          emptyDescription="Add customers and score them using an active model."
        />
      </div>

      <EChartsBox
        title="Top Global Churn Contributors"
        subtitle={
          featImp.data?.algorithm ? `Active Model: ${featImp.data.algorithm}` : "Global feature importance"
        }
        ariaLabel="Top Global Churn Contributors Chart"
        option={featOption}
        loading={featImp.isLoading}
        emptyTitle="No trained model found"
        emptyDescription="Upload or generate a dataset and train a model to view global feature importance."
      />
    </AppShell>
  );
}
