"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Card, EmptyState, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function AuditLogsPage() {
  const logs = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => apiFetch<any[]>("/admin/audit-logs"),
  });

  return (
    <AppShell
      title="Audit Logs"
      subtitle="Immutable security, data ingestion, and ML governance event trail"
    >
      {logs.isLoading ? (
        <Skeleton className="h-64" />
      ) : logs.data && logs.data.length > 0 ? (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">IP Address</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {logs.data.map((log) => (
                <tr key={log.id}>
                  <td className="px-4 py-3">
                    <Badge variant="info">{log.action}</Badge>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">
                    {log.resource_type} ({log.resource_id?.slice(0, 8) || "—"})
                  </td>
                  <td className="px-4 py-3 text-xs">{log.ip_address || "—"}</td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      ) : (
        <EmptyState
          title="No audit events yet"
          description="Security and ML governance actions will appear here."
        />
      )}
    </AppShell>
  );
}
