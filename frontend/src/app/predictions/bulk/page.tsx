"use client";

import React, { useState } from "react";
import { Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Button, Card, ErrorBanner, RiskBadge } from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

export default function BulkPredictionPage() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const data = await apiFetch<any>("/predictions/bulk", {
        method: "POST",
        body: form,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bulk prediction failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell
      title="Bulk CSV Prediction"
      subtitle="Score hundreds or thousands of customer records in a single batch"
    >
      {error && <ErrorBanner message={error} />}

      <Card className="p-6">
        <form onSubmit={handleUpload} className="flex flex-wrap items-center gap-4">
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="text-sm"
          />
          <Button type="submit" disabled={!file || loading}>
            <Upload className="h-4 w-4" />
            {loading ? "Scoring Batch..." : "Run Bulk Prediction"}
          </Button>
        </form>
      </Card>

      {result && (
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap gap-6 text-sm">
            <div>
              <span className="text-muted-foreground">Total Scored:</span>{" "}
              <span className="font-semibold">{result.total_predictions}</span>
            </div>
            <div>
              <span className="text-muted-foreground">High Risk Count:</span>{" "}
              <span className="font-semibold text-rose-600">{result.high_risk_count}</span>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-xs uppercase text-muted-foreground">
                <tr>
                  <th className="py-2 pr-4">Customer ID</th>
                  <th className="py-2 pr-4">Probability</th>
                  <th className="py-2 pr-4">Risk Tier</th>
                  <th className="py-2">Health Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {result.results.map((r: any, i: number) => (
                  <tr key={i}>
                    <td className="py-2 pr-4 font-medium">{r.external_customer_id}</td>
                    <td className="py-2 pr-4">{(r.churn_probability * 100).toFixed(1)}%</td>
                    <td className="py-2 pr-4">
                      <RiskBadge risk={r.risk_category} />
                    </td>
                    <td className="py-2">{r.health_score}/100</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </AppShell>
  );
}
