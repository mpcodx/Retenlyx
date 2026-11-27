"use client";

import React from "react";
import { useParams } from "next/navigation";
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
import { Badge, Card, EmptyState, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function DataQualityPage() {
  const { id } = useParams<{ id: string }>();

  const quality = useQuery({
    queryKey: ["dataset-validation", id],
    queryFn: () => apiFetch<any>(`/datasets/${id}/validation`),
  });

  const eda = quality.data?.eda_summary;
  const hasChurnByContract = (eda?.churn_by_contract?.length || 0) > 0;
  const hasChurnByTenure = (eda?.churn_by_tenure?.length || 0) > 0;

  const contractDist = Object.entries(eda?.categorical_distributions?.Contract || {}).map(
    ([group, count]) => ({ group, count })
  );
  const paymentDist = Object.entries(eda?.categorical_distributions?.PaymentMethod || {}).map(
    ([group, count]) => ({ group, count })
  );
  const numericEntries = Object.entries(eda?.numeric_stats || {}) as Array<[string, any]>;

  return (
    <AppShell
      title="Data Quality & EDA Report"
      subtitle="Schema validation, missingness, feature distributions, and churn segmentation"
    >
      {quality.isLoading ? (
        <Skeleton className="h-64" />
      ) : quality.isError ? (
        <ErrorBanner message={(quality.error as Error).message} />
      ) : (
        <div className="space-y-6">
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Validation Summary</h2>
              <Badge
                variant={
                  quality.data.validation_status === "passed"
                    ? "success"
                    : quality.data.validation_status === "warning"
                    ? "warning"
                    : "danger"
                }
              >
                {quality.data.validation_status}
              </Badge>
            </div>
            <div className="grid gap-4 sm:grid-cols-3 text-sm">
              <div>
                <p className="text-xs text-muted-foreground">Rows</p>
                <p className="font-semibold">{quality.data.validation_report.row_count}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Duplicate Rows</p>
                <p className="font-semibold">{quality.data.validation_report.duplicate_rows}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Schema Compatible</p>
                <p className="font-semibold">
                  {quality.data.validation_report.schema_compatible ? "Yes" : "No"}
                </p>
              </div>
            </div>
            {quality.data.validation_report.warnings?.length > 0 && (
              <div className="text-xs text-amber-600 space-y-1">
                {quality.data.validation_report.warnings.map((w: string, i: number) => (
                  <p key={i}>• {w}</p>
                ))}
              </div>
            )}
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-5 space-y-3">
              <h2 className="text-sm font-semibold">Churn Rate by Contract Type</h2>
              {hasChurnByContract ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={eda.churn_by_contract}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="group" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="churn_rate" fill="#e11d48" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  title="No 'Churn' target column"
                  description="This dataset is unlabeled (for bulk scoring). Upload a labeled dataset with 'Churn' to view churn rate segmentation."
                />
              )}
            </Card>

            <Card className="p-5 space-y-3">
              <h2 className="text-sm font-semibold">Churn Rate by Tenure Bucket</h2>
              {hasChurnByTenure ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={eda.churn_by_tenure}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="group" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="churn_rate" fill="#2563eb" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  title="No 'Churn' target column"
                  description="Tenure churn segmentation is available for labeled training datasets."
                />
              )}
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-5 space-y-3">
              <h2 className="text-sm font-semibold">Customer Count by Contract</h2>
              {contractDist.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={contractDist}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="group" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#0f766e" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No contract data available.</p>
              )}
            </Card>

            <Card className="p-5 space-y-3">
              <h2 className="text-sm font-semibold">Customer Count by Payment Method</h2>
              {paymentDist.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={paymentDist}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                      <XAxis dataKey="group" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No payment method data available.</p>
              )}
            </Card>
          </div>

          {numericEntries.length > 0 && (
            <Card className="p-5 space-y-3 overflow-x-auto">
              <h2 className="text-sm font-semibold">Numeric Feature Statistics</h2>
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-muted-foreground uppercase">
                  <tr>
                    <th className="py-2 pr-4">Feature</th>
                    <th className="py-2 pr-4">Mean</th>
                    <th className="py-2 pr-4">Std</th>
                    <th className="py-2 pr-4">Min</th>
                    <th className="py-2 pr-4">Median</th>
                    <th className="py-2">Max</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {numericEntries.map(([col, s]) => (
                    <tr key={col}>
                      <td className="py-2 pr-4 font-medium">{col}</td>
                      <td className="py-2 pr-4">{s.mean}</td>
                      <td className="py-2 pr-4">{s.std}</td>
                      <td className="py-2 pr-4">{s.min}</td>
                      <td className="py-2 pr-4">{s.median}</td>
                      <td className="py-2">{s.max}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </div>
      )}
    </AppShell>
  );
}
