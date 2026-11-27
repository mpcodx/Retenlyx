"use client";

import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Play } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, DisclaimerBanner } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function WhatIfSimulatorPage() {
  const [prob, setProb] = useState(0.75);
  const [mrr, setMrr] = useState(90);
  const [discount, setDiscount] = useState(15);
  const [horizon, setHorizon] = useState(12);
  const [result, setResult] = useState<any>(null);

  const simMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/intelligence/simulator", {
        method: "POST",
        body: JSON.stringify({
          baseline_churn_prob: prob,
          monthly_charges: mrr,
          discount_pct: discount,
          horizon_months: horizon,
        }),
      }),
    onSuccess: (d) => setResult(d),
  });

  return (
    <AppShell
      title="Retention What-If Simulator"
      subtitle="Simulate interventions, costs, uncertainty intervals, and net incremental revenue"
    >
      <DisclaimerBanner text="Simulated outcomes are scenario estimates for planning. Only randomized experiments or validated uplift models establish causal treatment effects." />

      <Card className="p-5 space-y-4">
        <div className="grid gap-4 sm:grid-cols-4 text-xs">
          <div>
            <label className="block text-muted-foreground mb-1">Baseline Churn Prob ({prob})</label>
            <input
              type="number"
              step="0.05"
              min="0.05"
              max="0.95"
              value={prob}
              onChange={(e) => setProb(Number(e.target.value))}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-muted-foreground mb-1">Monthly Charges ($)</label>
            <input
              type="number"
              value={mrr}
              onChange={(e) => setMrr(Number(e.target.value))}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-muted-foreground mb-1">Discount Offer (%)</label>
            <input
              type="number"
              min="5"
              max="50"
              value={discount}
              onChange={(e) => setDiscount(Number(e.target.value))}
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
        </div>
        <Button loading={simMutation.isPending} onClick={() => simMutation.mutate()}>
          <Play className="h-4 w-4" />
          Simulate 7 Scenarios
        </Button>
      </Card>

      {result && (
        <div className="space-y-6">
          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">Net Incremental Value by Scenario ($)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={result.scenarios}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="net_incremental_value" fill="#2563eb" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-muted/40 uppercase text-muted-foreground">
                <tr>
                  <th className="px-4 py-3">Scenario</th>
                  <th className="px-4 py-3">Simulated Prob</th>
                  <th className="px-4 py-3">95% Uncertainty</th>
                  <th className="px-4 py-3">Cost</th>
                  <th className="px-4 py-3">Net Value</th>
                  <th className="px-4 py-3">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {result.scenarios.map((s: any) => (
                  <tr key={s.scenario_key}>
                    <td className="px-4 py-3 font-medium">{s.label}</td>
                    <td className="px-4 py-3">{(s.simulated_churn_prob * 100).toFixed(1)}%</td>
                    <td className="px-4 py-3">
                      {(s.uncertainty_interval[0] * 100).toFixed(1)}% –{" "}
                      {(s.uncertainty_interval[1] * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-3">${s.intervention_cost}</td>
                    <td className="px-4 py-3 font-semibold text-emerald-600">
                      ${s.net_incremental_value}
                    </td>
                    <td className="px-4 py-3">
                      <Badge>{s.evidence_type}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
