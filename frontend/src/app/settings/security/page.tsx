"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, ShieldAlert, ShieldCheck, Trash2 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, DisclaimerBanner, ErrorBanner, Skeleton } from "@/components/ui";
import { API_BASE, apiFetch, ApiError } from "@/lib/api";
import { getStoredAuth } from "@/lib/auth";

export default function SecurityCenterPage() {
  const qc = useQueryClient();
  const [severityFilter, setSeverityFilter] = useState("");
  const [mfaSecret, setMfaSecret] = useState<string | null>(null);
  const [mfaUri, setMfaUri] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const overview = useQuery({
    queryKey: ["sec-overview"],
    queryFn: () => apiFetch<any>("/security/overview"),
  });

  const events = useQuery({
    queryKey: ["sec-events", severityFilter],
    queryFn: () =>
      apiFetch<any[]>(
        `/security/events${severityFilter ? `?severity=${severityFilter}` : ""}`
      ),
  });

  const sessions = useQuery({
    queryKey: ["sec-sessions"],
    queryFn: () => apiFetch<any[]>("/security/sessions"),
  });

  const mfaStatus = useQuery({
    queryKey: ["mfa-status"],
    queryFn: () => apiFetch<{ mfa_enabled: boolean }>("/auth/mfa/status"),
  });

  const setupMfa = useMutation({
    mutationFn: () => apiFetch<{ secret: string; provisioning_uri: string }>("/auth/mfa/setup", { method: "POST" }),
    onSuccess: (d) => {
      setMfaSecret(d.secret);
      setMfaUri(d.provisioning_uri);
      setErr(null);
    },
  });

  const verifyMfa = useMutation({
    mutationFn: () =>
      apiFetch("/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ code: totpCode }),
      }),
    onSuccess: () => {
      setMsg("TOTP Multi-Factor Authentication enabled.");
      setMfaSecret(null);
      setTotpCode("");
      qc.invalidateQueries({ queryKey: ["mfa-status"] });
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Invalid TOTP code"),
  });

  const revokeSession = useMutation({
    mutationFn: (id: string) => apiFetch(`/security/sessions/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sec-sessions"] }),
  });

  const exportCsv = async () => {
    const auth = getStoredAuth();
    const res = await fetch(`${API_BASE}/security/events/export`, {
      headers: auth?.access_token ? { Authorization: `Bearer ${auth.access_token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "churniq_security_events.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      title="Security Center"
      subtitle="Active sessions, login telemetry, TOTP MFA, AI guardrails, and incident timeline"
      actions={
        <Button variant="outline" onClick={exportCsv}>
          <Download className="h-4 w-4" />
          Export Security CSV
        </Button>
      }
    >
      <DisclaimerBanner text="Security controls provide defense-in-depth telemetry and access enforcement; formal regulatory compliance requires independent organizational auditing." />

      {err && <ErrorBanner message={err} />}
      {msg && (
        <Card className="border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {msg}
        </Card>
      )}

      {overview.isLoading ? (
        <Skeleton className="h-28" />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Card className="p-4">
            <p className="text-xs text-muted-foreground">Active Sessions</p>
            <p className="mt-1 text-2xl font-semibold">{overview.data?.active_sessions ?? 0}</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-muted-foreground">Failed Logins</p>
            <p className="mt-1 text-2xl font-semibold text-amber-600">
              {overview.data?.failed_login_attempts ?? 0}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-muted-foreground">High Severity Alerts</p>
            <p className="mt-1 text-2xl font-semibold text-rose-600">
              {overview.data?.high_severity_events ?? 0}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-muted-foreground">Active API Keys</p>
            <p className="mt-1 text-2xl font-semibold">{overview.data?.active_api_keys ?? 0}</p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-muted-foreground">AI Agent Actions</p>
            <p className="mt-1 text-2xl font-semibold">{overview.data?.ai_agent_executions ?? 0}</p>
          </Card>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Multi-Factor Authentication (TOTP)
            </h2>
            <Badge variant={mfaStatus.data?.mfa_enabled ? "success" : "warning"}>
              {mfaStatus.data?.mfa_enabled ? "Enabled" : "Not Enabled"}
            </Badge>
          </div>
          {!mfaSecret ? (
            <Button variant="outline" loading={setupMfa.isPending} onClick={() => setupMfa.mutate()}>
              {mfaStatus.data?.mfa_enabled ? "Rotate TOTP Secret" : "Setup TOTP MFA"}
            </Button>
          ) : (
            <div className="space-y-2 text-xs">
              <p>
                Authenticator Secret: <code className="rounded bg-muted px-2 py-0.5">{mfaSecret}</code>
              </p>
              {mfaUri && <p className="break-all text-muted-foreground">URI: {mfaUri}</p>}
              <div className="flex gap-2 pt-1">
                <input
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  placeholder="6-digit TOTP code"
                  className="rounded-lg border border-border bg-background px-3 py-1.5 text-sm"
                />
                <Button loading={verifyMfa.isPending} onClick={() => verifyMfa.mutate()}>
                  Verify & Enable
                </Button>
              </div>
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Active Device Sessions</h2>
          <div className="space-y-2 max-h-48 overflow-y-auto text-xs">
            {(sessions.data || []).map((s) => (
              <div key={s.id} className="flex items-center justify-between rounded border border-border p-2.5">
                <div>
                  <p className="font-medium">{s.ip_address || "Unknown IP"}</p>
                  <p className="text-muted-foreground truncate max-w-[260px]">{s.user_agent || "Browser"}</p>
                </div>
                {s.is_revoked ? (
                  <Badge variant="danger">Revoked</Badge>
                ) : (
                  <Button variant="outline" onClick={() => revokeSession.mutate(s.id)}>
                    <Trash2 className="h-3.5 w-3.5" />
                    Revoke
                  </Button>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-amber-500" />
            Security Event Timeline
          </h2>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="rounded-lg border border-border bg-background px-3 py-1.5 text-xs"
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="info">Info</option>
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border uppercase text-muted-foreground">
              <tr>
                <th className="py-2 pr-3">Severity</th>
                <th className="py-2 pr-3">Event</th>
                <th className="py-2 pr-3">Summary</th>
                <th className="py-2 pr-3">IP</th>
                <th className="py-2">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(events.data || []).map((ev) => (
                <tr key={ev.id}>
                  <td className="py-2 pr-3">
                    <Badge
                      variant={
                        ev.severity === "high" || ev.severity === "critical"
                          ? "danger"
                          : ev.severity === "medium"
                          ? "warning"
                          : "info"
                      }
                    >
                      {ev.severity}
                    </Badge>
                  </td>
                  <td className="py-2 pr-3 font-mono">{ev.event_type}</td>
                  <td className="py-2 pr-3">{ev.summary}</td>
                  <td className="py-2 pr-3">{ev.ip_address || "—"}</td>
                  <td className="py-2 text-muted-foreground">
                    {new Date(ev.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </AppShell>
  );
}
