"use client";

import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Calculator } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button, Card } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function BudgetPlannerPage() {
  const [budget, setBudget] = useState(1000);
  const [capacity, setCapacity] = useState(20);
  const [objective, setObjective] = useState("net_value");
  const [cost, setCost] = useState(45);
  const [result, setResult] = useState<any>(null);

  const optMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/intelligence/budget/optimize", {
        method: "POST",
        body: JSON.stringify({
          total_budget: budget,
          max_interventions: capacity,
          objective,
          default_intervention_cost: cost,
        }),
      }),
    onSuccess: (d) => setResult(d),
  });

  return (
    <AppShell
      title="Retention Budget Planner"
      subtitle="Constrained MILP optimization across budget, operational capacity, uplift, and customer value"
    >
      <Card className="p-5 space-y-4">
        <div className="grid gap-4 sm:grid-cols-4 text-xs">
          <div>
            <label className="block text-muted-foreground mb-1">Total Budget ($)</label>
            <input
              type="number"
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-muted-foreground mb-1">Max Interventions</label>
            <input
              type="number"
              value={capacity}
              onChange={(e) => setCapacity(Number(e.target.value))}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-muted-foreground mb-1">Cost per Action ($)</label>
            <input
              type="number"
              value={cost}
              onChange={(e) => setCost(Number(e.target.value))}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-muted-foreground mb-1">Objective</label>
            <select
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            >
              <option value="net_value">Maximize Net ARR Value</option>
              <option value="retained_customers">Maximize Retained Customers</option>
            </select>
          </div>
        </div>
        <Button loading={optMutation.isPending} onClick={() => optMutation.mutate()}>
          <Calculator className="h-4 w-4" />
          Optimize Allocation
        </Button>
      </Card>

      {result && (
        <div className="space-y-4">
          <Card className="p-5 text-sm space-y-1">
            <p className="font-semibold">{result.explanation}</p>
            <p className="text-xs text-muted-foreground">
              Budget Used: ${result.budget_used} / ${result.budget_available} • Expected Net Value: $
              {result.expected_net_value}
            </p>
          </Card>

          {result.selected_customers.length > 0 && (
            <Card className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border bg-muted/40 uppercase text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Risk Prob</th>
                    <th className="px-4 py-3">Est. Uplift</th>
                    <th className="px-4 py-3">Cost</th>
                    <th className="px-4 py-3">Expected Net Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {result.selected_customers.map((c: any) => (
                    <tr key={c.customer_id}>
                      <td className="px-4 py-3 font-medium">{c.external_customer_id}</td>
                      <td className="px-4 py-3">{(c.churn_probability * 100).toFixed(1)}%</td>
                      <td className="px-4 py-3">{(c.estimated_uplift * 100).toFixed(1)}%</td>
                      <td className="px-4 py-3">${c.intervention_cost}</td>
                      <td className="px-4 py-3 font-semibold text-emerald-600">${c.net_value}</td>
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
