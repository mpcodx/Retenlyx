"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Sparkles } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import {
  Badge,
  Button,
  Card,
  DisclaimerBanner,
  ErrorBanner,
  RiskBadge,
  RiskGauge,
  Skeleton,
} from "@/components/ui";
import { API_BASE, apiFetch, ApiError } from "@/lib/api";
import { getStoredAuth } from "@/lib/auth";

const FEATURE_LABELS: Record<string, string> = {
  tenure: "Customer Tenure",
  tenure_years: "Tenure (Years)",
  is_early_tenure: "Early Tenure (≤ 6 mo)",
  is_long_tenure: "Long-Term Tenure (≥ 24 mo)",
  is_month_to_month: "Month-to-Month Contract",
  "Contract_Month-to-month": "Month-to-Month Contract",
  "Contract_One year": "1-Year Contract",
  "Contract_Two year": "2-Year Contract",
  TechSupport_No: "No Tech Support",
  TechSupport_Yes: "Has Tech Support",
  OnlineSecurity_No: "No Online Security",
  OnlineSecurity_Yes: "Has Online Security",
  is_electronic_check: "Electronic Check Payment",
  "PaymentMethod_Electronic check": "Electronic Check Payment",
  is_fiber_optic: "Fiber Optic Internet",
  "InternetService_Fiber optic": "Fiber Optic Internet",
  InternetService_DSL: "DSL Internet",
  MonthlyCharges: "Monthly Charges",
  TotalCharges: "Total Lifetime Spend",
  avg_monthly_spend: "Average Monthly Spend",
  charge_to_avg_ratio: "Current vs. Avg Spend Ratio",
  total_charge_growth: "Cumulative Billing Growth",
  charges_per_service: "Spend per Active Service",
  active_addon_services: "Active Add-on Services",
  is_paperless: "Paperless Billing",
  PaperlessBilling_Yes: "Paperless Billing",
  has_family_ties: "Partner / Dependents",
  has_support_or_security: "Support or Security Bundle",
  high_risk_combo: "Short-Tenure Fiber + Monthly Plan",
  support_tickets_count: "Support Tickets",
  support_ticket_rate: "Support Ticket Frequency",
  payment_delays_count: "Payment Delays",
  payment_delay_rate: "Payment Delay Frequency",
};

function formatFeatureName(raw: string): string {
  if (FEATURE_LABELS[raw]) return FEATURE_LABELS[raw];
  return raw
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

const PRESETS: Record<string, any> = {
  high_risk: {
    customerID: "PRESET-HIGH-01",
    gender: "Female",
    PhoneService: "Yes",
    MultipleLines: "Yes",
    tenure: 2,
    Contract: "Month-to-month",
    PaymentMethod: "Electronic check",
    InternetService: "Fiber optic",
    TechSupport: "No",
    OnlineSecurity: "No",
    OnlineBackup: "No",
    DeviceProtection: "No",
    StreamingTV: "Yes",
    StreamingMovies: "Yes",
    PaperlessBilling: "Yes",
    SeniorCitizen: 0,
    Partner: "No",
    Dependents: "No",
    MonthlyCharges: 96.5,
    TotalCharges: 193.0,
    support_tickets_count: 4,
    payment_delays_count: 2,
  },
  medium_risk: {
    customerID: "PRESET-MED-01",
    gender: "Male",
    PhoneService: "Yes",
    MultipleLines: "No",
    tenure: 14,
    Contract: "Month-to-month",
    PaymentMethod: "Mailed check",
    InternetService: "DSL",
    TechSupport: "Yes",
    OnlineSecurity: "No",
    OnlineBackup: "Yes",
    DeviceProtection: "No",
    StreamingTV: "No",
    StreamingMovies: "No",
    PaperlessBilling: "Yes",
    SeniorCitizen: 0,
    Partner: "Yes",
    Dependents: "No",
    MonthlyCharges: 58.0,
    TotalCharges: 812.0,
    support_tickets_count: 1,
    payment_delays_count: 0,
  },
  low_risk: {
    customerID: "PRESET-LOW-01",
    gender: "Female",
    PhoneService: "Yes",
    MultipleLines: "No",
    tenure: 54,
    Contract: "Two year",
    PaymentMethod: "Bank transfer (automatic)",
    InternetService: "DSL",
    TechSupport: "Yes",
    OnlineSecurity: "Yes",
    OnlineBackup: "Yes",
    DeviceProtection: "Yes",
    StreamingTV: "No",
    StreamingMovies: "No",
    PaperlessBilling: "No",
    SeniorCitizen: 0,
    Partner: "Yes",
    Dependents: "Yes",
    MonthlyCharges: 64.0,
    TotalCharges: 3456.0,
    support_tickets_count: 0,
    payment_delays_count: 0,
  },
};

export default function PredictionsPage() {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [latestResult, setLatestResult] = useState<any>(null);
  const [selectedCustomerId, setSelectedCustomerId] = useState<string>("");
  const [threshold, setThreshold] = useState<number>(0.5);
  const [features, setFeatures] = useState(PRESETS.high_risk);

  const customers = useQuery({
    queryKey: ["customers-dropdown"],
    queryFn: () => apiFetch<{ items: any[] }>("/customers?page_size=50"),
  });

  const history = useQuery({
    queryKey: ["predictions"],
    queryFn: () => apiFetch<any[]>("/predictions"),
  });

  const predictMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>("/predictions", {
        method: "POST",
        body: JSON.stringify({
          customer_id: selectedCustomerId || null,
          threshold,
          features,
        }),
      }),
    onSuccess: (data) => {
      setError(null);
      setLatestResult(data);
      qc.invalidateQueries({ queryKey: ["predictions"] });
      qc.invalidateQueries({ queryKey: ["customers"] });
      qc.invalidateQueries({ queryKey: ["retention"] });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Prediction failed");
    },
  });

  const handleSelectCustomer = (custId: string) => {
    setSelectedCustomerId(custId);
    if (!custId) return;
    const found = (customers.data?.items || []).find((c) => c.id === custId);
    if (found) {
      setFeatures({
        ...features,
        customerID: found.external_customer_id,
        tenure: found.tenure ?? 6,
        Contract: found.contract || "Month-to-month",
        PaymentMethod: found.payment_method || "Electronic check",
        InternetService: found.internet_service || "Fiber optic",
        TechSupport: found.tech_support || "No",
        OnlineSecurity: found.online_security || "No",
        MonthlyCharges: found.monthly_charges ?? 85,
        TotalCharges: found.total_charges ?? 510,
        support_tickets_count: found.support_tickets_count ?? 0,
        payment_delays_count: found.payment_delays_count ?? 0,
      });
    }
  };

  const handleExportCsv = async () => {
    const auth = getStoredAuth();
    const res = await fetch(`${API_BASE}/predictions/export/csv`, {
      headers: auth?.access_token ? { Authorization: `Bearer ${auth.access_token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "churniq_predictions.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      title="Predictions & Explainability"
      subtitle="Score customers with presets or live profiles, tune threshold, and inspect SHAP drivers"
      actions={
        <Button variant="outline" onClick={handleExportCsv}>
          <Download className="h-4 w-4" />
          Export CSV
        </Button>
      }
    >
      <DisclaimerBanner text="Feature attributions reflect statistical model contributions, not proven causal effects." />

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">Prediction Inputs</h2>
            <div className="flex flex-wrap gap-1.5">
              <Button
                variant="outline"
                onClick={() => {
                  setSelectedCustomerId("");
                  setFeatures(PRESETS.high_risk);
                }}
              >
                High-Risk Preset
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setSelectedCustomerId("");
                  setFeatures(PRESETS.medium_risk);
                }}
              >
                Medium Preset
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setSelectedCustomerId("");
                  setFeatures(PRESETS.low_risk);
                }}
              >
                Loyal Preset
              </Button>
            </div>
          </div>

          <div>
            <label className="text-xs text-muted-foreground">
              Load Saved Customer (optional)
            </label>
            <select
              value={selectedCustomerId}
              onChange={(e) => handleSelectCustomer(e.target.value)}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
            >
              <option value="">Manual / Preset Input</option>
              {(customers.data?.items || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.external_customer_id} {c.full_name ? `— ${c.full_name}` : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="text-xs text-muted-foreground">Customer ID</label>
              <input
                value={features.customerID}
                onChange={(e) => setFeatures({ ...features, customerID: e.target.value })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Tenure (months)</label>
              <input
                type="number"
                value={features.tenure}
                onChange={(e) => setFeatures({ ...features, tenure: Number(e.target.value) })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Contract</label>
              <select
                value={features.Contract}
                onChange={(e) => setFeatures({ ...features, Contract: e.target.value })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                <option value="Month-to-month">Month-to-month</option>
                <option value="One year">One year</option>
                <option value="Two year">Two year</option>
              </select>
            </div>

            <div>
              <label className="text-xs text-muted-foreground">Payment Method</label>
              <select
                value={features.PaymentMethod}
                onChange={(e) => setFeatures({ ...features, PaymentMethod: e.target.value })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                <option value="Electronic check">Electronic check</option>
                <option value="Mailed check">Mailed check</option>
                <option value="Bank transfer (automatic)">Bank transfer (automatic)</option>
                <option value="Credit card (automatic)">Credit card (automatic)</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Internet Service</label>
              <select
                value={features.InternetService}
                onChange={(e) => setFeatures({ ...features, InternetService: e.target.value })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                <option value="Fiber optic">Fiber optic</option>
                <option value="DSL">DSL</option>
                <option value="No">No</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Tech Support</label>
              <select
                value={features.TechSupport}
                onChange={(e) => setFeatures({ ...features, TechSupport: e.target.value })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div>
              <label className="text-xs text-muted-foreground">Online Security</label>
              <select
                value={features.OnlineSecurity}
                onChange={(e) => setFeatures({ ...features, OnlineSecurity: e.target.value })}
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Monthly Charges ($)</label>
              <input
                type="number"
                value={features.MonthlyCharges}
                onChange={(e) =>
                  setFeatures({ ...features, MonthlyCharges: Number(e.target.value) })
                }
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Total Charges ($)</label>
              <input
                type="number"
                value={features.TotalCharges}
                onChange={(e) =>
                  setFeatures({ ...features, TotalCharges: Number(e.target.value) })
                }
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="text-xs text-muted-foreground">Support Tickets</label>
              <input
                type="number"
                min={0}
                value={features.support_tickets_count}
                onChange={(e) =>
                  setFeatures({ ...features, support_tickets_count: Number(e.target.value) })
                }
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground">Payment Delays</label>
              <input
                type="number"
                min={0}
                value={features.payment_delays_count}
                onChange={(e) =>
                  setFeatures({ ...features, payment_delays_count: Number(e.target.value) })
                }
                className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground">
                Threshold ({threshold.toFixed(2)})
              </label>
              <input
                type="range"
                min={0.15}
                max={0.85}
                step={0.05}
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
                className="w-full mt-2"
              />
            </div>
          </div>

          <Button
            onClick={() => predictMutation.mutate()}
            loading={predictMutation.isPending}
            className="w-full"
          >
            {!predictMutation.isPending && <Sparkles className="h-4 w-4" />}
            {predictMutation.isPending ? "Running Inference & SHAP..." : "Predict Churn Risk"}
          </Button>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold">Prediction, SHAP & Retention Actions</h2>
          {predictMutation.isPending ? (
            <div className="space-y-3">
              <Skeleton className="h-12" />
              <Skeleton className="h-24" />
              <Skeleton className="h-20" />
            </div>
          ) : latestResult ? (
            <div className="space-y-4 transition-opacity duration-200">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-3xl font-semibold">
                    {(latestResult.churn_probability * 100).toFixed(1)}%
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Health Score: {latestResult.health_score}/100 • Threshold:{" "}
                    {latestResult.threshold_used}
                  </p>
                </div>
                <RiskBadge risk={latestResult.risk_category} />
              </div>
              <RiskGauge probability={latestResult.churn_probability} />

              {latestResult.explanation && (
                <div className="space-y-3 border-t border-border pt-3">
                  <div className="rounded-lg bg-muted/40 p-3 text-xs space-y-1">
                    <p className="font-semibold text-foreground">Why this score?</p>
                    <p className="text-muted-foreground">
                      Top factors increasing risk:{" "}
                      <span className="font-medium text-foreground">
                        {latestResult.explanation.positive_contributors
                          .slice(0, 3)
                          .map((c: any) => formatFeatureName(c.feature))
                          .join(", ") || "None"}
                      </span>
                      . Factors helping retain:{" "}
                      <span className="font-medium text-foreground">
                        {latestResult.explanation.negative_contributors
                          .slice(0, 3)
                          .map((c: any) => formatFeatureName(c.feature))
                          .join(", ") || "None"}
                      </span>
                      .
                    </p>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2 text-xs">
                    <div className="space-y-2">
                      <p className="font-semibold text-rose-600">
                        Top Churn Risk Drivers (+)
                      </p>
                      {latestResult.explanation.positive_contributors.map(
                        (c: any, i: number) => {
                          const width = Math.min(100, Math.round(Math.abs(c.contribution) * 90));
                          return (
                            <div key={i} className="space-y-1">
                              <div className="flex justify-between">
                                <span className="font-medium">
                                  {formatFeatureName(c.feature)}
                                </span>
                                <span className="text-rose-600">
                                  +{c.contribution.toFixed(2)}
                                </span>
                              </div>
                              <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                                <div
                                  className="h-full rounded-full bg-rose-500"
                                  style={{ width: `${Math.max(8, width)}%` }}
                                />
                              </div>
                            </div>
                          );
                        }
                      )}
                    </div>

                    <div className="space-y-2">
                      <p className="font-semibold text-emerald-600">
                        Top Retention Drivers (-)
                      </p>
                      {latestResult.explanation.negative_contributors.map(
                        (c: any, i: number) => {
                          const width = Math.min(100, Math.round(Math.abs(c.contribution) * 90));
                          return (
                            <div key={i} className="space-y-1">
                              <div className="flex justify-between">
                                <span className="font-medium">
                                  {formatFeatureName(c.feature)}
                                </span>
                                <span className="text-emerald-600">
                                  {c.contribution.toFixed(2)}
                                </span>
                              </div>
                              <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                                <div
                                  className="h-full rounded-full bg-emerald-500"
                                  style={{ width: `${Math.max(8, width)}%` }}
                                />
                              </div>
                            </div>
                          );
                        }
                      )}
                    </div>
                  </div>
                </div>
              )}

              {latestResult.recommendations?.length > 0 && (
                <div className="space-y-2 border-t border-border pt-3">
                  <p className="text-xs font-semibold">Recommended Retention Actions</p>
                  {latestResult.recommendations.map((rec: any) => (
                    <div
                      key={rec.id}
                      className="rounded-lg border border-border bg-muted/30 p-3 text-xs space-y-1"
                    >
                      <div className="flex items-center gap-2">
                        <Badge
                          variant={
                            rec.priority === "high"
                              ? "danger"
                              : rec.priority === "medium"
                              ? "warning"
                              : "success"
                          }
                        >
                          {rec.priority.toUpperCase()}
                        </Badge>
                        <span className="font-semibold text-foreground">
                          {rec.recommended_action}
                        </span>
                      </div>
                      <p className="text-muted-foreground">{rec.rationale}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              Choose a preset or saved customer and click Predict Churn Risk to view probability,
              SHAP drivers, and retention actions.
            </p>
          )}
        </Card>
      </div>

      <Card className="p-5 space-y-3">
        <h2 className="text-sm font-semibold">Recent Predictions</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-xs uppercase text-muted-foreground">
              <tr>
                <th className="py-2 pr-4">Customer ID</th>
                <th className="py-2 pr-4">Probability</th>
                <th className="py-2 pr-4">Risk</th>
                <th className="py-2 pr-4">Health Score</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(history.data || []).map((p) => (
                <tr key={p.id}>
                  <td className="py-2 pr-4 font-medium">{p.external_customer_id || "—"}</td>
                  <td className="py-2 pr-4">{(p.churn_probability * 100).toFixed(1)}%</td>
                  <td className="py-2 pr-4">
                    <RiskBadge risk={p.risk_category} />
                  </td>
                  <td className="py-2 pr-4">{p.health_score}/100</td>
                  <td className="py-2 text-xs text-muted-foreground">
                    {new Date(p.created_at).toLocaleString()}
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
