"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";

const COMMAND_ITEMS = [
  { label: "Executive Dashboard", href: "/dashboard", group: "Core" },
  { label: "Customers Directory", href: "/customers", group: "Core" },
  { label: "Single Prediction & SHAP", href: "/predictions", group: "Core" },
  { label: "Bulk CSV Prediction", href: "/predictions/bulk", group: "Core" },
  { label: "Datasets & Cleaning", href: "/datasets", group: "Data & ML" },
  { label: "ML Experiments & Custom Pipeline", href: "/ml/experiments", group: "Data & ML" },
  { label: "Model Registry & Rollback", href: "/ml/registry", group: "Data & ML" },
  { label: "Model Comparison", href: "/ml/comparison", group: "Data & ML" },
  { label: "MLOps Observability Center", href: "/ml/observability", group: "Data & ML" },
  { label: "Model Monitoring & Drift", href: "/ml/monitoring", group: "Data & ML" },
  { label: "Revenue Leak Intelligence", href: "/intelligence/revenue", group: "Advanced AI" },
  { label: "Customer Digital Twin & VoC", href: "/intelligence/digital-twin", group: "Advanced AI" },
  { label: "Retention What-If Simulator", href: "/intelligence/simulator", group: "Advanced AI" },
  { label: "Causal Insights (S/T/X-Learner)", href: "/intelligence/causal", group: "Advanced AI" },
  { label: "Retention Experiment Lab", href: "/intelligence/experiments", group: "Advanced AI" },
  { label: "AI Agent Control Center", href: "/intelligence/agents", group: "Advanced AI" },
  { label: "Churn Root Cause Explorer", href: "/intelligence/root-cause", group: "Advanced AI" },
  { label: "Customer Intelligence Graph", href: "/intelligence/graph", group: "Advanced AI" },
  { label: "Retention Budget Planner (MILP)", href: "/intelligence/budget", group: "Advanced AI" },
  { label: "Outcome & ROI + Benchmarks", href: "/intelligence/outcomes", group: "Advanced AI" },
  { label: "Security Center", href: "/settings/security", group: "Security & Admin" },
  { label: "Team & RBAC Management", href: "/settings/team", group: "Security & Admin" },
  { label: "API Keys", href: "/settings/api-keys", group: "Security & Admin" },
  { label: "Audit Logs", href: "/settings/audit-logs", group: "Security & Admin" },
  { label: "Organization Settings", href: "/settings/organization", group: "Security & Admin" },
];

export function CommandPalette() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeIdx, setActiveIdx] = useState(0);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((v) => !v);
        setQuery("");
        setActiveIdx(0);
      } else if (e.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const filtered = COMMAND_ITEMS.filter(
    (item) =>
      item.label.toLowerCase().includes(query.toLowerCase()) ||
      item.group.toLowerCase().includes(query.toLowerCase())
  );

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 pt-20 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Global Command Palette"
      onClick={() => setOpen(false)}
    >
      <div
        className="w-full max-w-lg rounded-xl border border-border bg-card shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2 border-b border-border px-4 py-3">
          <Search className="h-4 w-4 text-muted-foreground" />
          <input
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActiveIdx(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActiveIdx((i) => Math.min(filtered.length - 1, i + 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActiveIdx((i) => Math.max(0, i - 1));
              } else if (e.key === "Enter" && filtered[activeIdx]) {
                router.push(filtered[activeIdx].href);
                setOpen(false);
              }
            }}
            placeholder="Jump to any page or module... (Esc to close)"
            className="flex-1 bg-transparent text-sm outline-none"
          />
          <kbd className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
            ESC
          </kbd>
        </div>

        <div className="max-h-80 overflow-y-auto p-2 space-y-0.5">
          {filtered.length === 0 ? (
            <p className="p-4 text-center text-xs text-muted-foreground">No matching routes.</p>
          ) : (
            filtered.map((item, idx) => (
              <button
                key={item.href}
                type="button"
                onClick={() => {
                  router.push(item.href);
                  setOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition ${
                  idx === activeIdx ? "bg-primary/10 text-primary" : "hover:bg-muted"
                }`}
              >
                <span>{item.label}</span>
                <span className="text-[11px] text-muted-foreground">{item.group}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
