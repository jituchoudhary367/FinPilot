"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogOut, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function AppShell({ children }: { children: React.ReactNode }): React.JSX.Element {
  const { user, workspaces, activeWorkspace, selectWorkspace, logout, loading } = useAuth();
  const pathname = usePathname();

  const settingsHref = activeWorkspace
    ? `/workspaces/${activeWorkspace.id}/settings`
    : "/workspaces";

  const navItems = user
    ? [
        { href: "/overview", label: "Overview" },
        { href: "/research", label: "Research" },
        { href: "/reports", label: "Reports" },
        { href: "/portfolios", label: "Portfolios" },
        { href: "/data-sources", label: "Data Sources" },
        { href: "/qa", label: "QA & Evaluation" },
        { href: settingsHref, label: "Settings", matchPrefix: "/workspaces" },
      ]
    : [];

  function isNavActive(href: string, matchPrefix?: string): boolean {
    if (!pathname) return false;
    if (matchPrefix) return pathname.startsWith(matchPrefix);
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50/60 text-foreground">
      <header className="sticky top-0 z-30 border-b bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center gap-6">
            <Link href={user ? "/overview" : "/"} className="flex items-center gap-2 font-semibold">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-slate-900 text-xs font-bold text-white">
                FP
              </span>
              <span className="tracking-tight text-slate-900">FinPilot</span>
            </Link>

            {user ? (
              <nav aria-label="Main navigation" className="flex flex-wrap items-center gap-1">
                {navItems.map((item) => {
                  const active = isNavActive(item.href, item.matchPrefix);
                  return (
                    <Link
                      key={item.label}
                      href={item.href}
                      className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                        active
                          ? "bg-slate-900 text-white"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                      }`}
                    >
                      {item.label}
                    </Link>
                  );
                })}
              </nav>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {loading ? (
              <span className="text-xs text-muted-foreground">Checking session...</span>
            ) : user ? (
              <>
                {workspaces.length > 0 ? (
                  <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <span className="sr-only sm:not-sr-only">Workspace:</span>
                    <select
                      aria-label="Active workspace"
                      className="h-8 rounded-md border border-input bg-background px-2 text-xs font-medium text-foreground"
                      value={activeWorkspace?.id ?? ""}
                      onChange={(e) => selectWorkspace(e.target.value)}
                    >
                      {workspaces.map((ws) => (
                        <option key={ws.id} value={ws.id}>
                          {ws.name} ({ws.current_user_role})
                        </option>
                      ))}
                    </select>
                  </label>
                ) : null}

                <div className="hidden items-center gap-1.5 text-xs text-slate-600 sm:flex">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                  <span>{user.full_name}</span>
                  {activeWorkspace ? (
                    <Badge variant="outline" className="text-[10px] capitalize">
                      {activeWorkspace.current_user_role}
                    </Badge>
                  ) : null}
                </div>

                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void logout()}
                  aria-label="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  <span className="hidden sm:inline">Sign Out</span>
                </Button>
              </>
            ) : (
              <div className="flex items-center gap-2">
                <Link href="/login">
                  <Button variant="ghost" size="sm">
                    Sign In
                  </Button>
                </Link>
                <Link href="/register">
                  <Button size="sm">Create Account</Button>
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">{children}</main>

      <footer className="border-t bg-white py-4 text-xs text-muted-foreground">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 sm:px-6">
          <span>
            FinPilot Institutional Financial Research Platform · Decision-support research only (not
            investment advice)
          </span>
          <span>Workspace-isolated · Provenance & QA verified</span>
        </div>
      </footer>
    </div>
  );
}
