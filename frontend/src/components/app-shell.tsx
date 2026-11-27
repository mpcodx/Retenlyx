"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useIsFetching } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Brain,
  Database,
  FileBarChart,
  FlaskConical,
  GitCompare,
  KeyRound,
  Layers,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Moon,
  ScrollText,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Upload,
  Users,
} from "lucide-react";
import { clearStoredAuth, getStoredAuth } from "@/lib/auth";
import { useTheme } from "@/components/providers";
import { CommandPalette } from "@/components/command-palette";

const NAV_GROUPS = [
  {
    label: "Intelligence",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/customers", label: "Customers", icon: Users },
      { href: "/predictions", label: "Predictions", icon: Sparkles },
      { href: "/predictions/bulk", label: "Bulk Prediction", icon: Upload },
      { href: "/retention", label: "Retention Actions", icon: Lightbulb },
      { href: "/campaigns", label: "Campaigns", icon: Sparkles },
      { href: "/reports", label: "Reports", icon: FileBarChart },
    ],
  },
  {
    label: "Data & ML",
    items: [
      { href: "/datasets", label: "Datasets", icon: Database },
      { href: "/ml/experiments", label: "ML Experiments", icon: FlaskConical },
      { href: "/ml/registry", label: "Model Registry", icon: Layers },
      { href: "/ml/comparison", label: "Model Comparison", icon: GitCompare },
      { href: "/ml/feature-importance", label: "Feature Importance", icon: BarChart3 },
      { href: "/ml/monitoring", label: "Model Monitoring", icon: Activity },
      { href: "/ml/observability", label: "MLOps Observability", icon: Layers },
    ],
  },
  {
    label: "Advanced AI & Revenue",
    items: [
      { href: "/intelligence/revenue", label: "Revenue Intelligence", icon: BarChart3 },
      { href: "/intelligence/digital-twin", label: "Customer Digital Twin", icon: Users },
      { href: "/intelligence/simulator", label: "What-If Simulator", icon: Sparkles },
      { href: "/intelligence/causal", label: "Causal Insights", icon: Brain },
      { href: "/intelligence/experiments", label: "Experiment Lab", icon: FlaskConical },
      { href: "/intelligence/agents", label: "AI Agent Center", icon: Activity },
      { href: "/intelligence/root-cause", label: "Root Cause Explorer", icon: Lightbulb },
      { href: "/intelligence/graph", label: "Intelligence Graph", icon: GitCompare },
      { href: "/intelligence/budget", label: "Budget Planner", icon: Layers },
      { href: "/intelligence/outcomes", label: "Outcomes & Benchmarks", icon: ShieldCheck },
    ],
  },
  {
    label: "Organization",
    items: [
      { href: "/settings/security", label: "Security Center", icon: ShieldCheck },
      { href: "/settings/team", label: "Team", icon: Users },
      { href: "/settings/api-keys", label: "API Keys", icon: KeyRound },
      { href: "/settings/audit-logs", label: "Audit Logs", icon: ScrollText },
      { href: "/integrations", label: "Integrations", icon: Database },
      { href: "/settings/billing", label: "Billing & Usage", icon: FileBarChart },
      { href: "/settings/organization", label: "Settings", icon: Settings },
    ],
  },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const isFetching = useIsFetching();

  useEffect(() => {
    const auth = getStoredAuth();
    if (!auth) {
      router.replace("/login");
    } else if (!auth.organization_id) {
      router.replace("/onboarding");
    }
  }, [router]);

  const handleLogout = () => {
    clearStoredAuth();
    router.push("/login");
  };

  return (
    <div className="flex min-h-screen bg-background">
      <CommandPalette />
      <aside className="hidden w-64 shrink-0 border-r border-border bg-card lg:flex lg:flex-col">
        <div className="flex h-16 items-center gap-2.5 border-b border-border px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Brain className="h-4 w-4" />
          </div>
          <div>
            <span className="text-base font-semibold tracking-tight">Retenlyx</span>
            <p className="text-[11px] text-muted-foreground">Revenue Retention AI</p>
          </div>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                {group.label}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active =
                    pathname === item.href ||
                    (item.href !== "/dashboard" &&
                      item.href !== "/predictions" &&
                      pathname.startsWith(item.href));
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                        active
                          ? "bg-primary/10 text-primary"
                          : "text-muted-foreground hover:bg-muted hover:text-foreground"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-border p-3 space-y-1">
          <button
            onClick={toggleTheme}
            className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-muted-foreground hover:bg-muted hover:text-foreground"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            <span>{theme === "dark" ? "Light Theme" : "Dark Theme"}</span>
          </button>
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-rose-600 hover:bg-rose-500/10"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0 relative">
        {isFetching > 0 && (
          <div className="absolute top-0 left-0 right-0 h-0.5 overflow-hidden bg-primary/20 z-50">
            <div className="h-full w-1/3 bg-primary animate-pulse" />
          </div>
        )}
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-border bg-card px-6 py-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
            {subtitle && <p className="text-sm text-muted-foreground">{subtitle}</p>}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
          <span className="hidden sm:inline-flex items-center rounded border border-border px-2 py-1 text-[11px] text-muted-foreground">
            Ctrl+K
          </span>
        </header>

        <main className="flex-1 p-6 space-y-6">{children}</main>
      </div>
    </div>
  );
}
