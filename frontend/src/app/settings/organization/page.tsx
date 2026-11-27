"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Button, Card, ErrorBanner, Skeleton } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function OrganizationSettingsPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [defaultThresh, setDefaultThresh] = useState(0.5);
  const [highThresh, setHighThresh] = useState(0.7);
  const [medThresh, setMedThresh] = useState(0.4);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const org = useQuery({
    queryKey: ["organization"],
    queryFn: () => apiFetch<any>("/admin/organization"),
  });

  useEffect(() => {
    if (org.data) {
      setName(org.data.name);
      setDefaultThresh(org.data.default_churn_threshold);
      setHighThresh(org.data.high_risk_threshold);
      setMedThresh(org.data.medium_risk_threshold);
    }
  }, [org.data]);

  const updateMutation = useMutation({
    mutationFn: () =>
      apiFetch("/admin/organization", {
        method: "PATCH",
        body: JSON.stringify({
          name,
          default_churn_threshold: defaultThresh,
          high_risk_threshold: highThresh,
          medium_risk_threshold: medThresh,
        }),
      }),
    onSuccess: () => {
      setError(null);
      setSavedMsg("Organization settings saved.");
      qc.invalidateQueries({ queryKey: ["organization"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Update failed"),
  });

  return (
    <AppShell
      title="Organization Settings"
      subtitle="Configure tenant profile and churn risk classification thresholds"
    >
      {error && <ErrorBanner message={error} />}
      {savedMsg && (
        <Card className="border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {savedMsg}
        </Card>
      )}

      {org.isLoading ? (
        <Skeleton className="h-56" />
      ) : (
        <Card className="max-w-xl p-6 space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Organization Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium mb-1">
                Default Churn Threshold
              </label>
              <input
                type="number"
                step="0.05"
                min="0.05"
                max="0.95"
                value={defaultThresh}
                onChange={(e) => setDefaultThresh(Number(e.target.value))}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">High Risk Threshold</label>
              <input
                type="number"
                step="0.05"
                min="0.1"
                max="0.99"
                value={highThresh}
                onChange={(e) => setHighThresh(Number(e.target.value))}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Medium Risk Threshold</label>
              <input
                type="number"
                step="0.05"
                min="0.05"
                max="0.9"
                value={medThresh}
                onChange={(e) => setMedThresh(Number(e.target.value))}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
          </div>

          <Button
            onClick={() => updateMutation.mutate()}
            disabled={updateMutation.isPending}
          >
            {updateMutation.isPending ? "Saving..." : "Save Settings"}
          </Button>
        </Card>
      )}
    </AppShell>
  );
}
