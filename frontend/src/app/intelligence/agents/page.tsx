"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CheckCircle2, XCircle } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, DisclaimerBanner, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function AgentControlCenterPage() {
  const qc = useQueryClient();
  const [custId, setCustId] = useState("");
  const [agentName, setAgentName] = useState("risk_analyst");
  const [error, setError] = useState<string | null>(null);

  const customers = useQuery({
    queryKey: ["customers-agents"],
    queryFn: () => apiFetch<{ items: any[] }>("/customers?page_size=50"),
  });

  const registry = useQuery({
    queryKey: ["agent-registry"],
    queryFn: () => apiFetch<Record<string, any>>("/intelligence/agents/registry"),
  });

  const executions = useQuery({
    queryKey: ["agent-executions"],
    queryFn: () => apiFetch<any[]>("/intelligence/agents/executions"),
  });

  const runMutation = useMutation({
    mutationFn: () =>
      apiFetch("/intelligence/agents/execute", {
        method: "POST",
        body: JSON.stringify({
          agent_name: agentName,
          customer_id: custId,
          idempotency_key: `${agentName}-${custId}-${Date.now()}`,
        }),
      }),
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["agent-executions"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Agent execution failed"),
  });

  const approveMutation = useMutation({
    mutationFn: ({ id, approved }: { id: string; approved: boolean }) =>
      apiFetch(`/intelligence/agents/executions/${id}/approve`, {
        method: "POST",
        body: JSON.stringify({ approved }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agent-executions"] }),
  });

  return (
    <AppShell
      title="AI Agent Control Center"
      subtitle="Orchestrate specialized retention agents with restricted tools, idempotency, and human approval gates"
    >
      <DisclaimerBanner text="Agents proposing external communications, discounts, or billing changes require explicit human authorization before execution." />
      {error && <ErrorBanner message={error} />}

      <Card className="p-5 space-y-4">
        <h2 className="text-sm font-semibold">Execute Retention Agent</h2>
        <div className="flex flex-wrap gap-3">
          <select
            value={custId}
            onChange={(e) => setCustId(e.target.value)}
            className="flex-1 min-w-[220px] rounded-lg border border-border bg-background px-3 py-2 text-sm"
          >
            <option value="">Select target customer...</option>
            {(customers.data?.items || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.external_customer_id} {c.full_name ? `— ${c.full_name}` : ""}
              </option>
            ))}
          </select>

          <select
            value={agentName}
            onChange={(e) => setAgentName(e.target.value)}
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          >
            {Object.entries(registry.data || {}).map(([key, spec]) => (
              <option key={key} value={key}>
                {spec.name} {spec.requires_approval ? "(Requires Approval)" : "(Read-Only)"}
              </option>
            ))}
          </select>

          <Button
            disabled={!custId}
            loading={runMutation.isPending}
            onClick={() => runMutation.mutate()}
          >
            <Bot className="h-4 w-4" />
            Run Agent
          </Button>
        </div>
      </Card>

      {executions.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <div className="space-y-3">
          {(executions.data || []).map((ex) => (
            <Card key={ex.id} className="p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{ex.agent_name}</span>
                  <Badge
                    variant={
                      ex.approval_status === "pending_approval"
                        ? "warning"
                        : ex.approval_status === "rejected"
                        ? "danger"
                        : "success"
                    }
                  >
                    {ex.approval_status}
                  </Badge>
                  <span className="text-xs text-muted-foreground">{ex.latency_ms}ms</span>
                </div>
                {ex.approval_status === "pending_approval" && (
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      onClick={() => approveMutation.mutate({ id: ex.id, approved: true })}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                      Authorize
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() => approveMutation.mutate({ id: ex.id, approved: false })}
                    >
                      <XCircle className="h-3.5 w-3.5 text-rose-600" />
                      Reject
                    </Button>
                  </div>
                )}
              </div>
              {ex.proposed_external_action && (
                <p className="text-xs font-medium text-primary">
                  Proposed Action: {ex.proposed_external_action}
                </p>
              )}
              <pre className="rounded-lg bg-muted/40 p-3 text-xs overflow-x-auto">
                {JSON.stringify(ex.output_payload, null, 2)}
              </pre>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
