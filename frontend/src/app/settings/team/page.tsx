"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function TeamPage() {
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("analyst");
  const [error, setError] = useState<string | null>(null);

  const team = useQuery({
    queryKey: ["team"],
    queryFn: () => apiFetch<any[]>("/admin/team"),
  });

  const inviteMutation = useMutation({
    mutationFn: () =>
      apiFetch("/admin/team", {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, role }),
      }),
    onSuccess: () => {
      setError(null);
      setEmail("");
      setFullName("");
      qc.invalidateQueries({ queryKey: ["team"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Invite failed"),
  });

  return (
    <AppShell
      title="Team Management"
      subtitle="Manage organization members and role-based access control (RBAC)"
    >
      {error && <ErrorBanner message={error} />}

      <Card className="p-5 space-y-4">
        <h2 className="text-sm font-semibold">Add Team Member</h2>
        <div className="grid gap-3 sm:grid-cols-4">
          <input
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Full Name"
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <input
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email"
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
          >
            <option value="admin">Admin</option>
            <option value="ml_engineer">ML Engineer</option>
            <option value="analyst">Analyst</option>
            <option value="viewer">Viewer</option>
          </select>
          <Button
            disabled={!email || !fullName || inviteMutation.isPending}
            onClick={() => inviteMutation.mutate()}
          >
            <UserPlus className="h-4 w-4" />
            Add Member
          </Button>
        </div>
      </Card>

      {team.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-muted/40 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(team.data || []).map((m) => (
                <tr key={m.membership_id}>
                  <td className="px-4 py-3 font-medium">{m.full_name}</td>
                  <td className="px-4 py-3">{m.email}</td>
                  <td className="px-4 py-3">
                    <Badge variant="info">{m.role}</Badge>
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={m.is_active ? "success" : "danger"}>
                      {m.is_active ? "Active" : "Disabled"}
                    </Badge>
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
