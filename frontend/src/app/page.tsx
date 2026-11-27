"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Brain, ShieldCheck, Sparkles, TrendingUp } from "lucide-react";
import { getStoredAuth } from "@/lib/auth";
import { Button, Card } from "@/components/ui";

export default function LandingPage() {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    const auth = getStoredAuth();
    setSignedIn(Boolean(auth?.access_token && auth?.organization_id));
  }, []);

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Brain className="h-5 w-5" />
            </div>
            <span className="text-lg font-semibold tracking-tight">Retenlyx</span>
          </div>
          <div className="flex items-center gap-3">
            {signedIn ? (
              <Link href="/dashboard">
                <Button>
                  Open Dashboard
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button variant="outline">Sign In</Button>
                </Link>
                <Link href="/register">
                  <Button>Get Started</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto flex-1 max-w-6xl px-6 py-16 space-y-16">
        <section className="max-w-3xl space-y-5">
          <p className="inline-flex items-center rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-muted-foreground">
            Enterprise AI Customer Intelligence & Revenue Retention
          </p>
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            Predict Risk. Discover Why. Protect Revenue.
          </h1>
          <p className="text-base text-muted-foreground leading-relaxed">
            Retenlyx unifies reproducible churn prediction, SHAP explainability, causal uplift
            modeling, revenue-at-risk intelligence, and governed retention workflows in a
            strictly isolated multi-tenant SaaS platform.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link href={signedIn ? "/dashboard" : "/register"}>
              <Button>
                {signedIn ? "Go to Workspace" : "Create Organization Workspace"}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link href="/login">
              <Button variant="outline">Sign In to Existing Workspace</Button>
            </Link>
          </div>
        </section>

        <section className="grid gap-6 md:grid-cols-3">
          <Card className="p-6 space-y-2">
            <Sparkles className="h-5 w-5 text-primary" />
            <h2 className="font-semibold">Explainable ML & MLOps</h2>
            <p className="text-sm text-muted-foreground">
              Train Logistic Regression, Random Forest, and XGBoost pipelines with SHAP
              attributions, MLflow tracking, drift monitoring, and approval-gated promotion.
            </p>
          </Card>
          <Card className="p-6 space-y-2">
            <TrendingUp className="h-5 w-5 text-emerald-600" />
            <h2 className="font-semibold">Revenue & Causal Intelligence</h2>
            <p className="text-sm text-muted-foreground">
              Quantify MRR/ARR at risk, run What-If simulations, estimate CATE uplift, and
              allocate retention budgets with MILP optimization.
            </p>
          </Card>
          <Card className="p-6 space-y-2">
            <ShieldCheck className="h-5 w-5 text-amber-500" />
            <h2 className="font-semibold">Enterprise Security Center</h2>
            <p className="text-sm text-muted-foreground">
              TOTP MFA, refresh token rotation, brute-force lockout, RBAC, PII redaction,
              human-approved AI agents, and immutable audit trails.
            </p>
          </Card>
        </section>
      </main>
    </div>
  );
}
