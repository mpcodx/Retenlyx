"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageSquarePlus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, DisclaimerBanner, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function DigitalTwinPage() {
  const qc = useQueryClient();
  const [custId, setCustId] = useState("");
  const [channel, setChannel] = useState("support_ticket");
  const [sourceRef, setSourceRef] = useState("TICKET-101");
  const [content, setContent] = useState("");

  const customers = useQuery({
    queryKey: ["customers-list-twin"],
    queryFn: () => apiFetch<{ items: any[] }>("/customers?page_size=50"),
  });

  const twin = useQuery({
    queryKey: ["digital-twin", custId],
    enabled: !!custId,
    queryFn: () => apiFetch<any>(`/intelligence/digital-twin/${custId}`),
  });

  const addCommMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/intelligence/digital-twin/${custId}/communications`, {
        method: "POST",
        body: JSON.stringify({ channel, source_ref: sourceRef, content }),
      }),
    onSuccess: () => {
      setContent("");
      qc.invalidateQueries({ queryKey: ["digital-twin", custId] });
    },
  });

  return (
    <AppShell
      title="Customer Digital Twin & Voice of Customer"
      subtitle="Chronological provenance timeline and authorized communication intelligence"
    >
      <DisclaimerBanner text="All timeline entries originate strictly from recorded events, communications, predictions, and outcomes." />

      <Card className="p-5">
        <label className="block text-xs font-medium text-muted-foreground mb-1">
          Select Customer Profile
        </label>
        <select
          value={custId}
          onChange={(e) => setCustId(e.target.value)}
          className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
        >
          <option value="">Choose a customer...</option>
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
          description="Pick a customer above to inspect their Digital Twin timeline and Voice of Customer insights."
        />
      ) : twin.isLoading ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-5 space-y-4">
            <h2 className="text-sm font-semibold">Voice of Customer Summary</h2>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Communications</span>
                <span className="font-semibold">{twin.data.voc_summary.total_communications}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Cancellation Intent</span>
                <Badge
                  variant={twin.data.voc_summary.cancellation_intent_count > 0 ? "danger" : "success"}
                >
                  {twin.data.voc_summary.cancellation_intent_count}
                </Badge>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Avg Sentiment Score</span>
                <span className="font-semibold">
                  {twin.data.voc_summary.avg_sentiment_score ?? "—"}
                </span>
              </div>
            </div>

            <div className="border-t border-border pt-4 space-y-3">
              <h3 className="text-xs font-semibold">Log Customer Communication</h3>
              <select
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs"
              >
                <option value="support_ticket">Support Ticket</option>
                <option value="email">Email</option>
                <option value="survey">Survey</option>
                <option value="call_transcript">Call Transcript</option>
              </select>
              <input
                value={sourceRef}
                onChange={(e) => setSourceRef(e.target.value)}
                placeholder="Source Ref (e.g. ZD-104)"
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs"
              />
              <textarea
                rows={3}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Paste communication text to extract sentiment, topics & cancellation intent..."
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs"
              />
              <Button
                className="w-full"
                disabled={!content.trim()}
                loading={addCommMutation.isPending}
                onClick={() => addCommMutation.mutate()}
              >
                <MessageSquarePlus className="h-3.5 w-3.5" />
                Analyze & Log Communication
              </Button>
            </div>
          </Card>

          <Card className="p-5 space-y-3 lg:col-span-2">
            <h2 className="text-sm font-semibold">Chronological Customer Timeline</h2>
            {twin.data.timeline.length > 0 ? (
              <div className="space-y-2.5 max-h-[500px] overflow-y-auto">
                {twin.data.timeline.map((item: any, idx: number) => (
                  <div key={idx} className="rounded-lg border border-border p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <Badge variant="info">{item.category}</Badge>
                      <span className="text-muted-foreground">
                        {new Date(item.timestamp).toLocaleString()} • {item.source}
                      </span>
                    </div>
                    <p className="font-medium text-sm">{item.summary}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">No recorded events yet for this customer.</p>
            )}
          </Card>
        </div>
      )}
    </AppShell>
  );
}
