"use client";

import { useEffect, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function RequireAuth({ children }: { children: ReactNode }): React.JSX.Element {
  const { user, loading, sessionExpired } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace(sessionExpired ? "/login?expired=1" : "/login");
    }
  }, [loading, user, sessionExpired, router]);

  if (loading) {
    return (
      <div className="space-y-4" role="status" aria-label="Verifying authentication">
        <div className="h-7 w-48 animate-pulse rounded bg-muted" />
        <div className="h-32 w-full animate-pulse rounded-xl bg-muted" />
      </div>
    );
  }

  if (!user) {
    return (
      <Card className="mx-auto max-w-md">
        <CardHeader>
          <CardTitle>Authentication Required</CardTitle>
          <CardDescription>
            {sessionExpired
              ? "Your session has expired. Please sign in again."
              : "Sign in to access FinPilot workspaces."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link href={sessionExpired ? "/login?expired=1" : "/login"}>
            <Button>Go to Sign In</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  return <>{children}</>;
}
