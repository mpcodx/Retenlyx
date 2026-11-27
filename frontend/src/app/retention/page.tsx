"use client";

import React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import {
  Badge,
  Button,
  Card,
  DisclaimerBanner,
  EmptyState,
  Skeleton,
} from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function RetentionPage() {
  const qc = useQueryClient();
  const recs = useQuery({
    queryKey: ["retention", "recommendations"],
    queryFn: () => apiFetch<any[]>("/retention/recommendations"),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/retention/recommendations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["retention", "recommendations"] }),
  });

  return (
    <AppShell
      title="Retention Recommendations"
      subtitle="Rule-traceable retention interventions prioritized by churn risk"
    >
      <DisclaimerBanner text="Recommendations are generated from explicit business rules and customer attributes. They do not guarantee churn prevention unless validated by controlled outcome experiments." />

      {recs.isLoading ? (
        <Skeleton className="h-56" />
      ) : recs.data && recs.data.length > 0 ? (
        <div className="space-y-3">
          {recs.data.map((r) => (
            <Card key={r.id} className="p-5 flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1 max-w-2xl">
                <div className="flex items-center gap-2">
                  <Badge
                    variant={
                      r.priority === "high"
                        ? "danger"
                        : r.priority === "medium"
                        ? "warning"
                        : "success"
                    }
                  >
                    {r.priority} priority
                  </Badge>
                  <span className="text-xs text-muted-foreground font-mono">{r.rule_id}</span>
                  <Badge>{r.status}</Badge>
                </div>
                <p className="font-semibold text-sm pt-1">{r.recommended_action}</p>
                <p className="text-xs text-muted-foreground">{r.rationale}</p>
              </div>
              {r.status === "pending" && (
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    onClick={() => updateMutation.mutate({ id: r.id, status: "dismissed" })}
                  >
                    Dismiss
                  </Button>
                  <Button
                    onClick={() => updateMutation.mutate({ id: r.id, status: "accepted" })}
                  >
                    Accept
                  </Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No retention recommendations yet"
          description="Score customers on Predictions or Bulk Prediction to generate rule-based retention actions."
          action={
            <Link href="/predictions">
              <Button>Run Prediction</Button>
            </Link>
          }
        />
      )}
    </AppShell>
  );
}
