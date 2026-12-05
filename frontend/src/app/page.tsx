import Link from "next/link";

import { FoundationStatus } from "@/components/foundation-status";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage(): React.JSX.Element {
  return (
    <div className="space-y-8">
      <section className="space-y-4">
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          FinPilot Identity &amp; Workspace Foundation
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground sm:text-base">
          Phase 2 establishes secure cookie-based authentication, persistent session revocation,
          RBAC workspace authorization, PostgreSQL Row-Level Security, and security audit logging.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link href="/login">
            <Button variant="default">Sign in</Button>
          </Link>
          <Link href="/register">
            <Button variant="outline">Create account</Button>
          </Link>
          <Link href="/workspaces">
            <Button variant="secondary">Open Workspaces</Button>
          </Link>
        </div>
      </section>

      <FoundationStatus />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Implemented Security Foundations</CardTitle>
          <CardDescription>Active Phase 1 &amp; Phase 2 capabilities.</CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-2 text-sm text-muted-foreground sm:grid-cols-2">
            <li>• Argon2id password hashing + HttpOnly JWT/refresh cookies</li>
            <li>• CSRF double-submit verification + Redis auth rate limiting</li>
            <li>• Multi-tenant workspaces with Owner/Admin/Member/Viewer RBAC</li>
            <li>• PostgreSQL Row-Level Security (RLS) + append-only audit logs</li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
