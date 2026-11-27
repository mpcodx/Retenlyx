"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Card, DisclaimerBanner, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function RootCauseExplorerPage() {
  const rc = useQuery({
    queryKey: ["intel-root-causes"],
    queryFn: () => apiFetch<any>("/intelligence/root-causes"),
  });

  return (
    <AppShell
      title="Churn Root Cause Explorer"
      subtitle="Evidence-backed churn patterns across contract, payment, service, and VoC topics"
    >
      <DisclaimerBanner text="Patterns marked 'predicted_correlation' reflect statistical association in model scores; only 'observed_outcome' or randomized experiments validate causal drivers." />

      {rc.isLoading ? (
        <Skeleton className="h-56" />
      ) : (
        <div className="space-y-6">
          <Card className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-muted/40 uppercase text-muted-foreground">
                <tr>
                  <th className="px-4 py-3">Dimension</th>
                  <th className="px-4 py-3">Segment</th>
                  <th className="px-4 py-3">Customers</th>
                  <th className="px-4 py-3">High Risk</th>
                  <th className="px-4 py-3">Avg Pred Risk</th>
                  <th className="px-4 py-3">Observed Churn</th>
                  <th className="px-4 py-3">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(rc.data?.segment_patterns || []).map((p: any, i: number) => (
                  <tr key={i}>
                    <td className="px-4 py-3 font-medium">{p.dimension}</td>
                    <td className="px-4 py-3">{p.segment}</td>
                    <td className="px-4 py-3">{p.customer_count}</td>
                    <td className="px-4 py-3 text-rose-600">{p.high_risk_count}</td>
                    <td className="px-4 py-3">{(p.avg_predicted_risk * 100).toFixed(1)}%</td>
                    <td className="px-4 py-3">
                      {p.observed_churn_rate != null
                        ? `${(p.observed_churn_rate * 100).toFixed(1)}%`
                        : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={p.evidence_type === "observed_outcome" ? "success" : "info"}>
                        {p.evidence_type}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">Voice of Customer Topic Drivers</h2>
            <div className="grid gap-3 sm:grid-cols-3 text-xs">
              {(rc.data?.voc_topic_drivers || []).map((v: any) => (
                <div key={v.topic} className="rounded-lg border border-border p-3">
                  <p className="font-semibold">{v.topic}</p>
                  <p className="text-muted-foreground">
                    {v.mentions} mentions • {v.cancellation_intent} cancellation intent
                  </p>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
