"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { env } from "@/lib/env";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps): React.JSX.Element {
  const router = useRouter();
  const { user, workspaces, activeWorkspace, selectWorkspace, logout, loading } = useAuth();

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="border-b bg-card/60 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-4">
            <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-foreground">
                FP
              </span>
              <span>{env.NEXT_PUBLIC_APP_NAME}</span>
            </Link>
            <Badge variant="secondary" className="hidden uppercase sm:inline-flex">
              {env.NEXT_PUBLIC_APP_ENV}
            </Badge>
            {user ? (
              <Link
                href="/workspaces"
                className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
              >
                Workspaces
              </Link>
            ) : null}
          </div>

          <div className="flex items-center gap-2">
            {loading ? (
              <span className="text-xs text-muted-foreground">Checking session...</span>
            ) : user ? (
              <>
                {workspaces.length > 0 && activeWorkspace ? (
                  <select
                    aria-label="Active workspace"
                    value={activeWorkspace.id}
                    onChange={(event) => {
                      const nextId = event.target.value;
                      selectWorkspace(nextId);
                      router.push(`/workspaces/${nextId}/settings`);
                    }}
                    className="h-8 max-w-[180px] rounded-md border border-input bg-background px-2 text-xs font-medium"
                  >
                    {workspaces.map((ws) => (
                      <option key={ws.id} value={ws.id}>
                        {ws.name} ({ws.current_user_role})
                      </option>
                    ))}
                  </select>
                ) : null}
                <span className="hidden text-xs text-muted-foreground md:inline">
                  {user.full_name}
                </span>
                <Button variant="outline" size="sm" onClick={() => void logout()}>
                  Sign out
                </Button>
              </>
            ) : (
              <>
                <Link href="/login">
                  <Button variant="ghost" size="sm">
                    Sign in
                  </Button>
                </Link>
                <Link href="/register">
                  <Button variant="default" size="sm">
                    Register
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">{children}</main>

      <footer className="border-t py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 text-xs text-muted-foreground sm:px-6">
          <span>{env.NEXT_PUBLIC_APP_NAME} — Identity &amp; Workspace Foundation</span>
          <span>API Prefix: {env.NEXT_PUBLIC_API_V1_PREFIX}</span>
        </div>
      </footer>
    </div>
  );
}
