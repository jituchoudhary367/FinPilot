"use client";

import React, { createContext, useContext, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  Database,
  FileText,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  UserCheck,
  X,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { useTheme } from "@/components/providers/theme-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CommandPalette, type CommandAction } from "@/components/ui/command-palette";

const AppShellDepthContext = createContext(false);

interface NavGroup {
  label: string;
  items: Array<{
    href: string;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    matchPrefix?: string;
  }>;
}

export function AppShell({ children }: { children: React.ReactNode }): React.JSX.Element {
  const alreadyInShell = useContext(AppShellDepthContext);
  const { user, workspaces, activeWorkspace, selectWorkspace, logout, loading } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const pathname = usePathname();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);

  if (alreadyInShell) {
    return <>{children}</>;
  }

  const settingsHref = activeWorkspace
    ? `/workspaces/${activeWorkspace.id}/settings`
    : "/workspaces";

  const navGroups: NavGroup[] = user
    ? [
        {
          label: "Workbench",
          items: [
            { href: "/overview", label: "Overview", icon: LayoutDashboard },
            { href: "/research", label: "Research", icon: Sparkles },
            { href: "/reports", label: "Reports", icon: FileText },
          ],
        },
        {
          label: "Data & Markets",
          items: [
            { href: "/portfolios", label: "Portfolios", icon: FolderKanban },
            { href: "/financials", label: "Financial Explorer", icon: BarChart3 },
            { href: "/data-sources", label: "Data & MCP Gateway", icon: Database },
          ],
        },
        {
          label: "Governance",
          items: [
            { href: "/qa", label: "QA & Evaluation", icon: ShieldCheck },
            { href: "/operations", label: "Operations & Usage", icon: Activity },
          ],
        },
        {
          label: "Administration",
          items: [
            { href: settingsHref, label: "Settings", icon: Settings, matchPrefix: "/workspaces" },
            { href: "/account", label: "Account", icon: UserCheck },
          ],
        },
      ]
    : [];

  const commandActions: CommandAction[] = [
    ...navGroups.flatMap((g) =>
      g.items.map((item) => ({
        id: item.href,
        label: item.label,
        group: g.label,
        href: item.href,
      }))
    ),
    ...(user
      ? [
          {
            id: "new-research",
            label: "Launch New Research Workflow",
            group: "Quick Action",
            href: "/research/new",
            keywords: "create run agent company macro portfolio",
          },
          {
            id: "manage-workspaces",
            label: "Manage Workspaces",
            group: "Administration",
            href: "/workspaces",
          },
        ]
      : []),
  ];

  function isNavActive(href: string, matchPrefix?: string): boolean {
    if (!pathname) return false;
    if (matchPrefix) return pathname.startsWith(matchPrefix);
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <AppShellDepthContext.Provider value={true}>
      <div className="flex min-h-screen flex-col bg-background text-foreground">
        <header className="sticky top-0 z-30 h-14 border-b border-border bg-background/95 backdrop-blur">
          <div className="mx-auto flex h-full max-w-[1440px] items-center justify-between gap-3 px-4 sm:px-6">
            <div className="flex items-center gap-3">
              {user ? (
                <Button
                  variant="ghost"
                  size="icon"
                  className="lg:hidden"
                  onClick={() => setMobileMenuOpen((prev) => !prev)}
                  aria-label="Toggle navigation menu"
                >
                  {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
                </Button>
              ) : null}

              <Link
                href={user ? "/overview" : "/"}
                className="flex items-center gap-2.5 font-semibold"
              >
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-primary font-mono text-xs font-bold text-primary-foreground">
                  FP
                </span>
                <span className="tracking-tight text-foreground">FinPilot</span>
              </Link>

              {user ? (
                <button
                  type="button"
                  onClick={() => setCommandOpen(true)}
                  className="hidden items-center gap-2 rounded-md border bg-muted/40 px-2.5 py-1 text-xs text-muted-foreground transition-colors hover:bg-muted md:inline-flex"
                >
                  <Search className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Quick jump...</span>
                  <kbd className="rounded border bg-background px-1 font-mono text-[10px]">
                    Ctrl+K
                  </kbd>
                </button>
              ) : null}
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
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

                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={toggleTheme}
                    aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                    title={theme === "dark" ? "Light mode" : "Dark mode"}
                  >
                    {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                  </Button>

                  <div className="hidden items-center gap-1.5 text-xs text-muted-foreground sm:flex">
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    <span className="font-medium text-foreground">{user.full_name}</span>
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
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={toggleTheme}
                    aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                  >
                    {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                  </Button>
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

        <div className="mx-auto flex w-full max-w-[1440px] flex-1">
          {user ? (
            <aside
              className={`${
                mobileMenuOpen
                  ? "fixed inset-y-14 left-0 z-40 block w-64 overflow-y-auto bg-background shadow-xl"
                  : "hidden"
              } shrink-0 border-r border-border bg-secondary/50 px-3 py-5 lg:sticky lg:top-14 lg:block lg:h-[calc(100vh-3.5rem)] lg:w-60 lg:self-start lg:overflow-y-auto lg:shadow-none`}
            >
              <nav aria-label="Main navigation" className="space-y-5">
                {navGroups.map((group) => (
                  <div key={group.label} className="space-y-1">
                    <p className="px-2.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                      {group.label}
                    </p>
                    {group.items.map((item) => {
                      const active = isNavActive(item.href, item.matchPrefix);
                      const Icon = item.icon;
                      return (
                        <Link
                          key={item.label}
                          href={item.href}
                          onClick={() => setMobileMenuOpen(false)}
                          className={`flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                            active
                              ? "bg-primary text-primary-foreground shadow-sm"
                              : "text-muted-foreground hover:bg-muted hover:text-foreground"
                          }`}
                        >
                          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>{item.label}</span>
                        </Link>
                      );
                    })}
                  </div>
                ))}
              </nav>
            </aside>
          ) : null}

          <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8">{children}</main>
        </div>

        <footer className="border-t bg-card py-4 text-xs text-muted-foreground">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 px-4 sm:px-6">
            <span>FinPilot Institutional Research Workbench</span>
            <span>Research &amp; decision-support only — not investment advice.</span>
          </div>
        </footer>

        <CommandPalette open={commandOpen} onOpenChange={setCommandOpen} actions={commandActions} />
      </div>
    </AppShellDepthContext.Provider>
  );
}
