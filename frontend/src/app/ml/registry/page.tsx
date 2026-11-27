"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Rocket, XCircle } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function ModelRegistryPage() {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);

  const models = useQuery({
    queryKey: ["models"],
    queryFn: () => apiFetch<any[]>("/ml/models"),
  });

  const approveMutation = useMutation({
    mutationFn: ({ id, approved }: { id: string; approved: boolean }) => {
      setActiveId(id);
      return apiFetch<any>(`/ml/models/${id}/approve`, {
        method: "POST",
        body: JSON.stringify({
          approved,
          notes: approved ? "Approved via Registry UI" : "Rejected via Registry UI",
        }),
      });
    },
    onSuccess: (data) => {
      setError(null);
      setActiveId(null);
      setStatusMsg(
        data.approval_status === "approved"
          ? `Model ${data.name} (${data.version}) approved.`
          : `Model ${data.name} (${data.version}) rejected and archived.`
      );
      qc.invalidateQueries({ queryKey: ["models"] });
    },
    onError: (err) => {
      setActiveId(null);
      setError(err instanceof ApiError ? err.message : "Approval action failed");
    },
  });

  const promoteMutation = useMutation({
    mutationFn: (id: string) => {
      setActiveId(id);
      return apiFetch<any>(`/ml/models/${id}/promote`, { method: "POST" });
    },
    onSuccess: (data) => {
      setError(null);
      setActiveId(null);
      setStatusMsg(`Model ${data.name} (${data.version}) promoted to Production.`);
      qc.invalidateQueries({ queryKey: ["models"] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
      qc.invalidateQueries({ queryKey: ["monitoring"] });
    },
    onError: (err) => {
      setActiveId(null);
      setError(err instanceof ApiError ? err.message : "Promotion failed");
    },
  });

  return (
    <AppShell
      title="Model Registry"
      subtitle="Governed lifecycle: Development → Candidate → Approved → Production → Archived"
    >
      {error && <ErrorBanner message={error} />}
      {statusMsg && (
        <Card className="border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {statusMsg}
        </Card>
      )}

      {models.isLoading ? (
        <Skeleton className="h-56" />
      ) : models.data && models.data.length > 0 ? (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Stage</th>
                <th className="px-4 py-3">ROC-AUC</th>
                <th className="px-4 py-3">PR-AUC</th>
                <th className="px-4 py-3">F1</th>
                <th className="px-4 py-3">Threshold</th>
                <th className="px-4 py-3">Governance Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {models.data.map((m) => {
                const isRowBusy = activeId === m.id;
                return (
                  <tr key={m.id} className="hover:bg-muted/20">
                    <td className="px-4 py-3">
                      <p className="font-medium">{m.name}</p>
                      <p className="text-xs text-muted-foreground">{m.version}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge
                        variant={
                          m.stage === "Production"
                            ? "success"
                            : m.stage === "Approved"
                            ? "info"
                            : m.stage === "Candidate"
                            ? "warning"
                            : "neutral"
                        }
                      >
                        {m.stage}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">{m.metrics?.roc_auc ?? "—"}</td>
                    <td className="px-4 py-3">{m.metrics?.pr_auc ?? "—"}</td>
                    <td className="px-4 py-3">{m.metrics?.f1_score ?? "—"}</td>
                    <td className="px-4 py-3">{m.optimal_threshold}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-2">
                        {m.stage === "Production" ? (
                          <Badge variant="success">Active in Production</Badge>
                        ) : m.approval_status === "rejected" ? (
                          <Badge variant="danger">Rejected / Archived</Badge>
                        ) : m.approval_status !== "approved" ? (
                          <>
                            <Button
                              variant="outline"
                              loading={isRowBusy && approveMutation.isPending}
                              onClick={() =>
                                approveMutation.mutate({ id: m.id, approved: true })
                              }
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Approve
                            </Button>
                            <Button
                              variant="outline"
                              loading={isRowBusy && approveMutation.isPending}
                              onClick={() =>
                                approveMutation.mutate({ id: m.id, approved: false })
                              }
                            >
                              <XCircle className="h-3.5 w-3.5 text-rose-500" />
                              Reject
                            </Button>
                          </>
                        ) : (
                          <Button
                            loading={isRowBusy && promoteMutation.isPending}
                            onClick={() => promoteMutation.mutate(m.id)}
                          >
                            <Rocket className="h-3.5 w-3.5" />
                            Promote to Prod
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      ) : (
        <EmptyState
          title="No registered models"
          description="Run an ML experiment to register candidate models."
        />
      )}
    </AppShell>
  );
}
