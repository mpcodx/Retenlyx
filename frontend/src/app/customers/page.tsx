"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { EnterpriseTable } from "@/components/data-table";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  RiskBadge,
  Skeleton,
} from "@/components/ui";
import { apiFetch, ApiError } from "@/lib/api";

interface CustomerItem {
  id: string;
  external_customer_id: string;
  full_name: string | null;
  contract: string | null;
  tenure: number;
  monthly_charges: number;
  latest_churn_probability: number | null;
  risk_category: string | null;
  health_score: number | null;
  retention_status: string;
}

function generateCustomerId(): string {
  return `CUST-${Math.random().toString(36).substring(2, 8).toUpperCase()}`;
}

function createDefaultCustomer() {
  return {
    external_customer_id: generateCustomerId(),
    full_name: "",
    tenure: 6,
    contract: "Month-to-month",
    payment_method: "Electronic check",
    internet_service: "Fiber optic",
    monthly_charges: 85,
    total_charges: 510,
  };
}

export default function CustomersPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [newCust, setNewCust] = useState(createDefaultCustomer);

  const query = useQuery({
    queryKey: ["customers", search, riskFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (search) params.set("search", search);
      if (riskFilter) params.set("risk_category", riskFilter);
      return apiFetch<{ items: CustomerItem[]; total: number }>(
        `/customers?${params.toString()}`
      );
    },
  });

  const createMutation = useMutation({
    mutationFn: (payload: typeof newCust) =>
      apiFetch<CustomerItem>("/customers", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["customers"] });
      setNewCust(createDefaultCustomer());
      setShowCreate(false);
      setFormError(null);
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : "Failed to create customer");
    },
  });

  return (
    <AppShell
      title="Customers"
      subtitle="Monitor customer health scores, risk tiers, and retention status"
      actions={
        <Button
          onClick={() => {
            setShowCreate((v) => {
              if (!v) {
                setNewCust(createDefaultCustomer());
                setFormError(null);
              }
              return !v;
            });
          }}
        >
          <Plus className="h-4 w-4" />
          Add Customer
        </Button>
      }
    >
      {showCreate && (
        <Card className="p-5 space-y-4">
          <h2 className="text-sm font-semibold">New Customer Profile</h2>
          {formError && <ErrorBanner message={formError} />}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <input
              placeholder="External ID (e.g. CUST-1001)"
              value={newCust.external_customer_id}
              onChange={(e) =>
                setNewCust({ ...newCust, external_customer_id: e.target.value })
              }
              className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
            <input
              placeholder="Full Name"
              value={newCust.full_name}
              onChange={(e) => setNewCust({ ...newCust, full_name: e.target.value })}
              className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
            <select
              value={newCust.contract}
              onChange={(e) => setNewCust({ ...newCust, contract: e.target.value })}
              className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
            >
              <option value="Month-to-month">Month-to-month</option>
              <option value="One year">One year</option>
              <option value="Two year">Two year</option>
            </select>
            <input
              type="number"
              placeholder="Monthly Charges"
              value={newCust.monthly_charges}
              onChange={(e) =>
                setNewCust({ ...newCust, monthly_charges: Number(e.target.value) })
              }
              className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button
              disabled={createMutation.isPending || !newCust.external_customer_id}
              onClick={() => createMutation.mutate(newCust)}
            >
              {createMutation.isPending ? "Saving..." : "Save Customer"}
            </Button>
          </div>
        </Card>
      )}

      <Card className="p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by customer ID, name, or email..."
            className="w-full rounded-lg border border-border bg-background pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          value={riskFilter}
          onChange={(e) => setRiskFilter(e.target.value)}
          className="rounded-lg border border-border bg-background px-3 py-2 text-sm"
        >
          <option value="">All Risk Tiers</option>
          <option value="High">High Risk</option>
          <option value="Medium">Medium Risk</option>
          <option value="Low">Low Risk</option>
        </select>
      </Card>

      {query.isLoading ? (
        <Skeleton className="h-64" />
      ) : query.isError ? (
        <ErrorBanner message={(query.error as Error).message} />
      ) : query.data && query.data.items.length > 0 ? (
        <EnterpriseTable
          data={query.data.items}
          columns={
            [
              {
                accessorKey: "external_customer_id",
                header: "Customer ID",
                cell: ({ row }) => (
                  <Link
                    href={`/customers/${row.original.id}`}
                    className="font-medium text-primary hover:underline"
                  >
                    {row.original.external_customer_id}
                  </Link>
                ),
              },
              {
                accessorKey: "full_name",
                header: "Name",
                cell: ({ row }) => row.original.full_name || "—",
              },
              {
                accessorKey: "contract",
                header: "Contract",
                cell: ({ row }) => row.original.contract || "—",
              },
              {
                accessorKey: "tenure",
                header: "Tenure",
                cell: ({ row }) => `${row.original.tenure} mo`,
              },
              {
                accessorKey: "monthly_charges",
                header: "Monthly",
                cell: ({ row }) => `$${row.original.monthly_charges.toFixed(2)}`,
              },
              {
                accessorKey: "latest_churn_probability",
                header: "Est. Churn Prob",
                cell: ({ row }) =>
                  row.original.latest_churn_probability != null
                    ? `${(row.original.latest_churn_probability * 100).toFixed(1)}%`
                    : "—",
              },
              {
                accessorKey: "risk_category",
                header: "Risk",
                cell: ({ row }) => <RiskBadge risk={row.original.risk_category} />,
              },
              {
                accessorKey: "retention_status",
                header: "Retention",
                cell: ({ row }: { row: { original: CustomerItem } }) => (
                  <Badge>{row.original.retention_status}</Badge>
                ),
              },
            ]}
        />
      ) : (
        <EmptyState
          title="No customers found"
          description="Add a customer or adjust your search/filter criteria."
        />
      )}
    </AppShell>
  );
}
