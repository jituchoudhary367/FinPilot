import { FoundationStatus } from "@/components/foundation-status";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage(): React.JSX.Element {
  return (
    <div className="space-y-8">
      <section className="space-y-2">
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          FinPilot Platform Foundation
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground sm:text-base">
          Phase 1 establishes the core full-stack runtime, typed API client, database connectivity,
          and containerized development environment. Research workflows and agent capabilities will
          be introduced in subsequent phases.
        </p>
      </section>

      <FoundationStatus />

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Foundation Scope</CardTitle>
          <CardDescription>Active runtime components verified in Phase 1.</CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-2 text-sm text-muted-foreground sm:grid-cols-2">
            <li>• Next.js 15 App Router + TypeScript strict mode</li>
            <li>• Tailwind CSS + shadcn/ui component primitives</li>
            <li>• FastAPI versioned API + Pydantic Settings</li>
            <li>• Async PostgreSQL (SQLAlchemy 2.x + Alembic) & Redis</li>
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
