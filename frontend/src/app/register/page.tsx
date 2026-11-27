"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Brain } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { AuthTokens, setStoredAuth } from "@/lib/auth";
import { Button, Card, ErrorBanner } from "@/components/ui";

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  organization_name: z.string().optional(),
});

type RegisterForm = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({ resolver: zodResolver(registerSchema) });

  const onSubmit = async (values: RegisterForm) => {
    setError(null);
    try {
      const payload = {
        ...values,
        organization_name: values.organization_name?.trim() || undefined,
      };
      const tokens = await apiFetch<AuthTokens>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setStoredAuth(tokens);
      router.push(tokens.organization_id ? "/dashboard" : "/onboarding");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed");
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md p-8 space-y-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Brain className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold">Create your Retenlyx account</h1>
            <p className="text-xs text-muted-foreground">
              Predict Risk. Discover Why. Protect Revenue.
            </p>
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Full Name</label>
            <input
              {...register("full_name")}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              placeholder="Jane Doe"
            />
            {errors.full_name && (
              <p className="mt-1 text-xs text-rose-500">{errors.full_name.message}</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Work Email</label>
            <input
              type="email"
              {...register("email")}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              placeholder="jane@company.com"
            />
            {errors.email && (
              <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Password</label>
            <input
              type="password"
              {...register("password")}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              placeholder="Minimum 8 characters"
            />
            {errors.password && (
              <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">
              Organization Name <span className="text-muted-foreground">(optional)</span>
            </label>
            <input
              {...register("organization_name")}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm"
              placeholder="Acme Telecom"
            />
          </div>

          <Button type="submit" disabled={isSubmitting} className="w-full">
            {isSubmitting ? "Creating account..." : "Create Account"}
          </Button>
        </form>

        <p className="text-center text-sm text-muted-foreground">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
