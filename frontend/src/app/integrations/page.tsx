"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { Badge, Card, Skeleton } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function IntegrationsPage() {
  const integrations = useQuery({
    queryKey: ["integrations"],
    queryFn: () => apiFetch<any[]>("/admin/integrations"),
  });

  return (
    <AppShell
      title="Integrations"
      subtitle="Data sources, MLOps tracking, CRM, and notification connector status"
    >
      {integrations.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {(integrations.data || []).map((item) => (
            <Card key={item.id} className="p-5 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold text-sm">{item.name}</h2>
                <Badge variant={item.status === "configured" ? "success" : "warning"}>
                  {item.status}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">{item.category}</p>
              <p className="text-xs">{item.details}</p>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
