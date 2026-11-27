"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Card, DisclaimerBanner, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function RevenueIntelligencePage() {
  const [margin, setMargin] = useState(0.78);
  const [horizon, setHorizon] = useState(12);
  const [cost, setCost] = useState(45);

  const rev = useQuery({
    queryKey: ["intel-revenue", margin, horizon, cost],
    queryFn: () =>
      apiFetch<any>(
        `/intelligence/revenue?gross_margin_rate=${margin}&expected_horizon_months=${horizon}&avg_intervention_cost=${cost}`
      ),
  });

  return (
    <AppShell
      title="Revenue Leak Intelligence"
      subtitle="MRR/ARR at risk, CLV, concentration risk, and verified retention ROI"
    >
      <DisclaimerBanner text="Historical lost MRR reflects confirmed churned customers; Expected Loss is model-predicted; Incremental ROI is computed strictly from verified outcome records." />

      <Card className="p-5 grid gap-4 sm:grid-cols-3 text-xs">
        <div>
          <label className="block text-muted-foreground mb-1">Gross Margin Rate ({margin})</label>
          <input
            type="number"
            step="0.02"
            min="0.1"
            max="1"
            value={margin}
            onChange={(e) => setMargin(Number(e.target.value))}
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-muted-foreground mb-1">Horizon (Months)</label>
          <input
            type="number"
            min="1"
            max="36"
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-muted-foreground mb-1">Avg Intervention Cost ($)</label>
          <input
            type="number"
            min="0"
            value={cost}
            onChange={(e) => setCost(Number(e.target.value))}
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
        </div>
      </Card>

      {rev.isLoading ? (
        <Skeleton className="h-48" />
      ) : rev.isError ? (
        <ErrorBanner message={(rev.error as Error).message} />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Total MRR / ARR (Historical)</p>
              <p className="mt-2 text-2xl font-semibold">
                ${rev.data.historical_revenue.total_mrr.toLocaleString()}
              </p>
              <p className="text-xs text-muted-foreground">
                ARR: ${rev.data.historical_revenue.total_arr.toLocaleString()}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Predicted High-Risk MRR</p>
              <p className="mt-2 text-2xl font-semibold text-rose-600">
                ${rev.data.predicted_risk_revenue.high_risk_mrr.toLocaleString()}
              </p>
              <p className="text-xs text-muted-foreground">
                Expected Loss/yr: ${rev.data.predicted_risk_revenue.expected_arr_loss.toLocaleString()}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Average CLV</p>
              <p className="mt-2 text-2xl font-semibold">
                ${rev.data.predicted_risk_revenue.average_clv.toLocaleString()}
              </p>
              <p className="text-xs text-muted-foreground">
                Top 10% Concentration:{" "}
                {(rev.data.predicted_risk_revenue.top_10pct_concentration_share * 100).toFixed(1)}%
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Verified Incremental ROI</p>
              <p className="mt-2 text-2xl font-semibold text-emerald-600">
                {rev.data.experimental_and_outcome_roi.incremental_roi != null
                  ? `${(rev.data.experimental_and_outcome_roi.incremental_roi * 100).toFixed(1)}%`
                  : "Awaiting Outcomes"}
              </p>
              <p className="text-xs text-muted-foreground">
                Cost: ${rev.data.experimental_and_outcome_roi.estimated_campaign_cost}
              </p>
            </Card>
          </div>

          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">Expansion Opportunities (Low-Risk Loyal Customers)</h2>
            {rev.data.expansion_opportunities.length > 0 ? (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
                {rev.data.expansion_opportunities.map((e: any) => (
                  <div key={e.customer_id} className="rounded-lg border border-border p-3">
                    <p className="font-semibold">{e.external_customer_id}</p>
                    <p className="text-muted-foreground">
                      Current: ${e.current_mrr}/mo → Est. Upsell: +${e.estimated_upsell_mrr}/mo
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">No low-risk expansion candidates scored yet.</p>
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
