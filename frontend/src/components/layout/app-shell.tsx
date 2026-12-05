import type { ReactNode } from "react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { env } from "@/lib/env";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps): React.JSX.Element {
  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="border-b bg-card/60 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-foreground">
              FP
            </span>
            <span>{env.NEXT_PUBLIC_APP_NAME}</span>
          </Link>
          <div className="flex items-center gap-2">
            <Badge variant="secondary" className="uppercase">
              {env.NEXT_PUBLIC_APP_ENV}
            </Badge>
            <Badge variant="outline">Phase 1 Foundation</Badge>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">{children}</main>

      <footer className="border-t py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 text-xs text-muted-foreground sm:px-6">
          <span>{env.NEXT_PUBLIC_APP_NAME} Platform Foundation</span>
          <span>API Prefix: {env.NEXT_PUBLIC_API_V1_PREFIX}</span>
        </div>
      </footer>
    </div>
  );
}
