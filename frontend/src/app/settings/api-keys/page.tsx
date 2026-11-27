"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Trash2 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function ApiKeysPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [createdKey, setCreatedKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const keys = useQuery({
    queryKey: ["api-keys"],
    queryFn: () => apiFetch<any[]>("/admin/api-keys"),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/admin/api-keys", {
        method: "POST",
        body: JSON.stringify({ name }),
      }),
    onSuccess: (data) => {
      setError(null);
      setName("");
      setCreatedKey(data.raw_key);
      qc.invalidateQueries({ queryKey: ["api-keys"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Failed to create key"),
  });

  const revokeMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/admin/api-keys/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["api-keys"] }),
  });

  return (
    <AppShell
      title="API Keys"
      subtitle="Manage programmatic X-API-Key credentials scoped to your organization"
    >
      {error && <ErrorBanner message={error} />}

      {createdKey && (
        <Card className="border-emerald-500/40 bg-emerald-500/10 p-4 text-sm">
          <p className="font-semibold">New API Key Created (copy now — shown only once):</p>
          <code className="mt-1 block break-all rounded bg-background p-2 text-xs">
            {createdKey}
          </code>
        </Card>
      )}

      <Card className="p-5 flex flex-wrap items-center gap-3">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Key label (e.g. CRM Production Sync)"
          className="flex-1 min-w-[240px] rounded-lg border border-border bg-background px-3 py-2 text-sm"
        />
        <Button
          disabled={!name.trim() || createMutation.isPending}
          onClick={() => createMutation.mutate()}
        >
          <KeyRound className="h-4 w-4" />
          Generate API Key
        </Button>
      </Card>

      {keys.isLoading ? (
        <Skeleton className="h-40" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Prefix</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(keys.data || []).map((k) => (
                <tr key={k.id}>
                  <td className="px-4 py-3 font-medium">{k.name}</td>
                  <td className="px-4 py-3 font-mono text-xs">{k.key_prefix}...</td>
                  <td className="px-4 py-3">
                    <Badge variant={k.is_active ? "success" : "danger"}>
                      {k.is_active ? "Active" : "Revoked"}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {new Date(k.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3">
                    {k.is_active && (
                      <Button
                        variant="outline"
                        onClick={() => revokeMutation.mutate(k.id)}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Revoke
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </AppShell>
  );
}
