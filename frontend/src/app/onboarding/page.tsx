"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Building2 } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { getStoredAuth, setStoredAuth } from "@/lib/auth";
import { Button, Card, ErrorBanner } from "@/components/ui";

export default function OnboardingPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("Telecommunications");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim().length < 2) {
      setError("Organization name must be at least 2 characters.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const org = await apiFetch<{ id: string }>("/auth/organizations", {
        method: "POST",
        body: JSON.stringify({ name: name.trim(), industry }),
      });
      const current = getStoredAuth();
      if (current) {
        setStoredAuth({ ...current, organization_id: org.id, role: "owner" });
      }
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create organization");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-lg p-8 space-y-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold">Organization Onboarding</h1>
            <p className="text-sm text-muted-foreground">
              Set up your isolated tenant workspace for customer data & ML models.
            </p>
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Organization Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              placeholder="Acme Enterprise Inc."
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Industry</label>
            <select
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            >
              <option value="Telecommunications">Telecommunications</option>
              <option value="B2B SaaS">B2B SaaS</option>
              <option value="FinTech">FinTech</option>
              <option value="Media & Streaming">Media & Streaming</option>
              <option value="Other">Other</option>
            </select>
          </div>

          <Button type="submit" disabled={loading} className="w-full">
            {loading ? "Creating Workspace..." : "Launch Workspace"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
