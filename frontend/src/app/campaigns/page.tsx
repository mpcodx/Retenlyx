"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function CampaignsPage() {
  const recs = useQuery({
    queryKey: ["retention", "recommendations"],
    queryFn: () => apiFetch<any[]>("/retention/recommendations"),
  });

  const agentDrafts = useQuery({
    queryKey: ["agent-executions"],
    queryFn: () => apiFetch<any[]>("/intelligence/agents/executions"),
  });

  const drafts = (agentDrafts.data || []).filter(
    (a) => a.agent_name === "campaign_drafting" || a.agent_name === "retention_strategist"
  );

  return (
    <AppShell
      title="Retention Campaigns"
      subtitle="Active retention outreach queues and human-approved campaign drafts"
      actions={
        <Link href="/intelligence/agents">
          <Button>Draft New Campaign</Button>
        </Link>
      }
    >
      {recs.isLoading || agentDrafts.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">
              Accepted & Pending Retention Actions ({recs.data?.length ?? 0})
            </h2>
            {recs.data && recs.data.length > 0 ? (
              <div className="space-y-2 max-h-96 overflow-y-auto text-xs">
                {recs.data.slice(0, 20).map((r) => (
                  <div key={r.id} className="rounded border border-border p-3 space-y-1">
                    <div className="flex items-center justify-between">
                      <Badge variant={r.priority === "high" ? "danger" : "warning"}>
                        {r.priority}
                      </Badge>
                      <Badge>{r.status}</Badge>
                    </div>
                    <p className="font-medium">{r.recommended_action}</p>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                title="No campaign actions queued"
                description="Run predictions to generate rule-based retention actions."
              />
            )}
          </Card>

          <Card className="p-5 space-y-3">
            <h2 className="text-sm font-semibold">
              AI Campaign Drafts ({drafts.length})
            </h2>
            {drafts.length > 0 ? (
              <div className="space-y-2 max-h-96 overflow-y-auto text-xs">
                {drafts.map((d) => (
                  <div key={d.id} className="rounded border border-border p-3 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{d.agent_name}</span>
                      <Badge
                        variant={
                          d.approval_status === "pending_approval" ? "warning" : "success"
                        }
                      >
                        {d.approval_status}
                      </Badge>
                    </div>
                    <p className="text-muted-foreground">
                      {d.proposed_external_action || d.output_payload?.subject || "Draft"}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                title="No AI campaign drafts yet"
                description="Use AI Agent Center to draft a personalized campaign subject to approval."
              />
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
