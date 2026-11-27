"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import {
  Badge,
  Button,
  Card,
  DisclaimerBanner,
  ErrorBanner,
  RiskBadge,
  Skeleton,
} from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function CustomerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [noteText, setNoteText] = useState("");
  const [predError, setPredError] = useState<string | null>(null);

  const customer = useQuery({
    queryKey: ["customer", id],
    queryFn: () => apiFetch<any>(`/customers/${id}`),
  });

  const history = useQuery({
    queryKey: ["customer-predictions", id],
    queryFn: () => apiFetch<any[]>(`/customers/${id}/predictions`),
  });

  const scoreMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/predictions", {
        method: "POST",
        body: JSON.stringify({ customer_id: id }),
      }),
    onSuccess: () => {
      setPredError(null);
      qc.invalidateQueries({ queryKey: ["customer", id] });
      qc.invalidateQueries({ queryKey: ["customer-predictions", id] });
    },
    onError: (err) => {
      setPredError(err instanceof ApiError ? err.message : "Prediction failed");
    },
  });

  const noteMutation = useMutation({
    mutationFn: (note: string) =>
      apiFetch<any>(`/customers/${id}/notes`, {
        method: "POST",
        body: JSON.stringify({ note }),
      }),
    onSuccess: () => {
      setNoteText("");
      qc.invalidateQueries({ queryKey: ["customer", id] });
    },
  });

  const outcomeMutation = useMutation({
    mutationFn: (observed_churn: boolean) =>
      apiFetch<any>(`/customers/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          observed_churn,
          retention_status: observed_churn ? "churned" : "retained",
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["customer", id] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
      qc.invalidateQueries({ queryKey: ["monitoring"] });
    },
  });

  return (
    <AppShell
      title={customer.data ? `Customer ${customer.data.external_customer_id}` : "Customer Profile"}
      subtitle={customer.data?.full_name || "Subscription risk & retention history"}
      actions={
        <Button onClick={() => scoreMutation.mutate()} disabled={scoreMutation.isPending}>
          {scoreMutation.isPending ? "Scoring..." : "Score Churn Risk"}
        </Button>
      }
    >
      <DisclaimerBanner text="Churn probability and health score are statistical estimates from historical patterns, not guaranteed future behavior." />

      {predError && <ErrorBanner message={predError} />}

      {customer.isLoading ? (
        <Skeleton className="h-48" />
      ) : customer.isError ? (
        <ErrorBanner message={(customer.error as Error).message} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">Risk & Health Summary</h2>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Risk Tier</span>
              <RiskBadge risk={customer.data.risk_category} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Churn Probability</span>
              <span className="font-semibold">
                {customer.data.latest_churn_probability != null
                  ? `${(customer.data.latest_churn_probability * 100).toFixed(1)}%`
                  : "Unscored"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Health Score</span>
              <span className="font-semibold">
                {customer.data.health_score != null ? `${customer.data.health_score}/100` : "—"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Retention Status</span>
              <Badge>{customer.data.retention_status}</Badge>
            </div>
            <div className="border-t border-border pt-3 space-y-2">
              <p className="text-xs font-medium text-muted-foreground">
                Observed Outcome:{" "}
                <span className="text-foreground font-semibold">
                  {customer.data.observed_churn === true
                    ? "Churned"
                    : customer.data.observed_churn === false
                    ? "Retained"
                    : "Unlabeled"}
                </span>
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  loading={outcomeMutation.isPending}
                  onClick={() => outcomeMutation.mutate(false)}
                >
                  Mark Retained
                </Button>
                <Button
                  variant="danger"
                  loading={outcomeMutation.isPending}
                  onClick={() => outcomeMutation.mutate(true)}
                >
                  Mark Churned
                </Button>
              </div>
            </div>
          </Card>

          <Card className="p-5 space-y-2 lg:col-span-2">
            <h2 className="text-sm font-semibold">Subscription Attributes</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm pt-2">
              <div>
                <p className="text-xs text-muted-foreground">Contract</p>
                <p className="font-medium">{customer.data.contract || "—"}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Tenure</p>
                <p className="font-medium">{customer.data.tenure} months</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Monthly Charges</p>
                <p className="font-medium">${customer.data.monthly_charges}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Total Charges</p>
                <p className="font-medium">${customer.data.total_charges}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Payment Method</p>
                <p className="font-medium">{customer.data.payment_method || "—"}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Internet Service</p>
                <p className="font-medium">{customer.data.internet_service || "—"}</p>
              </div>
            </div>
          </Card>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Prediction History</h2>
          {history.data && history.data.length > 0 ? (
            <div className="space-y-2">
              {history.data.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between rounded-lg border border-border p-3 text-sm"
                >
                  <div>
                    <p className="font-medium">
                      {(p.churn_probability * 100).toFixed(1)}% probability
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {new Date(p.created_at).toLocaleString()}
                    </p>
                  </div>
                  <RiskBadge risk={p.risk_category} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No predictions recorded yet.</p>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Customer Notes</h2>
          <div className="flex gap-2">
            <input
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
              placeholder="Add retention outreach note..."
              className="flex-1 rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
            <Button
              disabled={!noteText.trim() || noteMutation.isPending}
              onClick={() => noteMutation.mutate(noteText.trim())}
            >
              Add Note
            </Button>
          </div>
          <div className="space-y-2 pt-2">
            {(customer.data?.notes || []).map((n: any, i: number) => (
              <div key={i} className="rounded-lg border border-border p-3 text-sm">
                <p>{n.note}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {n.author} • {new Date(n.created_at).toLocaleString()}
                </p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
