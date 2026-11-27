"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, Sparkles, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Skeleton,
} from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function DatasetsPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const datasets = useQuery({
    queryKey: ["datasets"],
    queryFn: () => apiFetch<any[]>("/datasets"),
  });

  const uploadMutation = useMutation({
    mutationFn: async () => {
      if (!file || !name.trim()) throw new Error("Provide dataset name and CSV file");
      const form = new FormData();
      form.append("name", name.trim());
      form.append("file", file);
      return apiFetch<any>("/datasets/upload", { method: "POST", body: form });
    },
    onSuccess: () => {
      setError(null);
      setName("");
      setFile(null);
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Upload failed"),
  });

  const synthMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/datasets/synthetic", {
        method: "POST",
        body: JSON.stringify({ name: "Telco Dev Benchmark", n_samples: 600, seed: 42 }),
      }),
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Generation failed"),
  });

  const importMutation = useMutation({
    mutationFn: (datasetId: string) =>
      apiFetch<{ imported_count: number }>(`/datasets/${datasetId}/import-customers`, {
        method: "POST",
      }),
    onSuccess: (data) => {
      setError(null);
      setStatusMsg(
        `Imported ${data.imported_count} customer record(s) (with observed churn labels when available).`
      );
      qc.invalidateQueries({ queryKey: ["customers"] });
      qc.invalidateQueries({ queryKey: ["analytics"] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : "Import failed"),
  });

  return (
    <AppShell
      title="Dataset Management"
      subtitle="Upload CSV datasets, inspect validation reports, or generate synthetic test data"
      actions={
        <Button
          variant="outline"
          disabled={synthMutation.isPending}
          onClick={() => synthMutation.mutate()}
        >
          <Sparkles className="h-4 w-4" />
          {synthMutation.isPending ? "Generating..." : "Generate Synthetic Dataset"}
        </Button>
      }
    >
      {error && <ErrorBanner message={error} />}
      {statusMsg && (
        <Card className="border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {statusMsg}
        </Card>
      )}

      <Card className="p-5 space-y-4">
        <div>
          <h2 className="text-sm font-semibold">Upload CSV Dataset</h2>
          <p className="text-xs text-muted-foreground">
            Automatically detects delimiters (, ; tab |), infers missing headers, trims whitespace,
            and cleans raw data before validation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Dataset Name (e.g. Q4 Telco Customers)"
            className="rounded-lg border border-border bg-background px-3 py-2 text-sm min-w-[240px]"
          />
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="text-sm"
          />
          <Button
            disabled={!file || !name.trim() || uploadMutation.isPending}
            onClick={() => uploadMutation.mutate()}
          >
            <Upload className="h-4 w-4" />
            {uploadMutation.isPending ? "Uploading..." : "Upload & Validate"}
          </Button>
        </div>
      </Card>

      {datasets.isLoading ? (
        <Skeleton className="h-48" />
      ) : datasets.data && datasets.data.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2">
          {datasets.data.map((ds) => {
            const latest = ds.versions?.[0];
            return (
              <Card key={ds.id} className="p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Database className="h-4 w-4 text-primary" />
                    <h3 className="font-semibold text-sm">{ds.name}</h3>
                  </div>
                  <div className="flex gap-1.5">
                    {ds.is_synthetic && <Badge variant="warning">Synthetic</Badge>}
                    {latest && (
                      <Badge
                        variant={
                          latest.validation_status === "passed"
                            ? "success"
                            : latest.validation_status === "warning"
                            ? "warning"
                            : "danger"
                        }
                      >
                        {latest.validation_status}
                      </Badge>
                    )}
                  </div>
                </div>
                {latest && (
                  <p className="text-xs text-muted-foreground">
                    Version {latest.version_number} • {latest.row_count} rows •{" "}
                    {latest.column_count} columns
                  </p>
                )}
                <div className="flex flex-wrap gap-2 pt-1">
                  <Link href={`/datasets/${ds.id}/quality`}>
                    <Button variant="outline">Data Quality & EDA</Button>
                  </Link>
                  <Button
                    variant="outline"
                    loading={importMutation.isPending}
                    onClick={() => importMutation.mutate(ds.id)}
                  >
                    Import Customers
                  </Button>
                  <Link href="/ml/experiments">
                    <Button>Train Model</Button>
                  </Link>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <EmptyState
          title="No datasets uploaded yet"
          description="Upload a Telco-compatible CSV or generate a synthetic dataset for pipeline testing."
        />
      )}
    </AppShell>
  );
}
