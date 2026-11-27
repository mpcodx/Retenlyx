"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Card, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function IntelligenceGraphPage() {
  const [custId, setCustId] = useState("");

  const customers = useQuery({
    queryKey: ["customers-graph"],
    queryFn: () => apiFetch<{ items: any[] }>("/customers?page_size=50"),
  });

  const graph = useQuery({
    queryKey: ["intel-graph", custId],
    enabled: !!custId,
    queryFn: () => apiFetch<any>(`/intelligence/graph/${custId}`),
  });

  return (
    <AppShell
      title="Customer Intelligence Graph"
      subtitle="Traceable relationship paths: Customer → Subscription → Payment → VoC → Signal → Action → Outcome"
    >
      <Card className="p-5">
        <select
          value={custId}
          onChange={(e) => setCustId(e.target.value)}
          className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
        >
          <option value="">Select a customer to explore graph...</option>
          {(customers.data?.items || []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.external_customer_id} {c.full_name ? `— ${c.full_name}` : ""}
            </option>
          ))}
        </select>
      </Card>

      {!custId ? (
        <EmptyState
          title="Select a customer"
          description="Choose a customer above to inspect their relationship graph and evidence paths."
        />
      ) : graph.isLoading ? (
        <Skeleton className="h-56" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">Graph Entities ({graph.data.node_count})</h2>
            <div className="space-y-2 text-xs">
              {graph.data.nodes.map((n: any) => (
                <div key={n.id} className="flex items-center justify-between rounded border border-border p-2.5">
                  <span className="font-medium">{n.label}</span>
                  <Badge variant="info">{n.type}</Badge>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">Relationship Paths ({graph.data.edge_count})</h2>
            <div className="space-y-2 text-xs">
              {graph.data.edges.map((e: any, i: number) => (
                <div key={i} className="rounded border border-border p-2.5 font-mono">
                  {e.source} —[{e.relation}]→ {e.target}
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
