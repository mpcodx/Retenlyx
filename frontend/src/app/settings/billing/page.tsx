"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Card, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function BillingAndUsagePage() {
  const billing = useQuery({
    queryKey: ["billing-usage"],
    queryFn: () => apiFetch<any>("/admin/billing-usage"),
  });

  return (
    <AppShell
      title="Billing & Usage"
      subtitle="Organization subscription plan and real-time metered resource consumption"
    >
      {billing.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <div className="space-y-6">
          <Card className="p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-xs text-muted-foreground">Active Organization Plan</p>
              <p className="text-xl font-semibold capitalize">
                {billing.data?.organization_name} — {billing.data?.plan_tier}
              </p>
            </div>
            <Badge variant="success">{billing.data?.billing_status}</Badge>
          </Card>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Customers</p>
              <p className="mt-2 text-2xl font-semibold">
                {billing.data?.usage?.customers ?? 0}
              </p>
              <p className="text-xs text-muted-foreground">
                Limit: {billing.data?.limits?.max_customers?.toLocaleString()}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Predictions</p>
              <p className="mt-2 text-2xl font-semibold">
                {billing.data?.usage?.predictions ?? 0}
              </p>
              <p className="text-xs text-muted-foreground">
                Limit: {billing.data?.limits?.max_monthly_predictions?.toLocaleString()}/mo
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Datasets</p>
              <p className="mt-2 text-2xl font-semibold">
                {billing.data?.usage?.datasets ?? 0}
              </p>
              <p className="text-xs text-muted-foreground">
                Limit: {billing.data?.limits?.max_datasets}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted-foreground">Trained Models</p>
              <p className="mt-2 text-2xl font-semibold">
                {billing.data?.usage?.models ?? 0}
              </p>
              <p className="text-xs text-muted-foreground">
                Limit: {billing.data?.limits?.max_models}
              </p>
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
