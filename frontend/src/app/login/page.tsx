"use client";

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, Eye, EyeOff } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { AuthSplitLayout } from "@/components/auth/auth-split-layout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError } from "@/lib/api-client";

function LoginForm(): React.JSX.Element {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { login, sessionExpired, clearSessionExpired } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isExpired = sessionExpired || searchParams.get("expired") === "1";

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      await login({ email, password });
      clearSessionExpired();
      router.push("/workspaces");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to sign in right now.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthSplitLayout
      eyebrow="Analyst Sign In"
      headline="Return to your research workspace."
      subheadline="Access multi-agent research workflows, verified financial records, QA evaluations, and auditable report exports."
    >
      <Card className="border-stone-200/90 bg-white shadow-[0_12px_36px_-18px_rgba(20,21,23,0.12)] dark:border-border dark:bg-card">
        <CardHeader className="space-y-1.5">
          <CardTitle className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
            Sign in to FinPilot
          </CardTitle>
          <CardDescription className="text-xs leading-relaxed">
            Authenticate with HttpOnly session cookies to access your isolated workspaces.
          </CardDescription>
        </CardHeader>

        <form onSubmit={(e) => void handleSubmit(e)}>
          <CardContent className="space-y-4">
            {isExpired ? (
              <Alert variant="warning">
                Your session expired or was revoked. Please sign in again.
              </Alert>
            ) : null}

            {error ? <Alert variant="destructive">{error}</Alert> : null}

            <div className="space-y-1.5">
              <Label htmlFor="login-email" className="text-xs font-medium">
                Work Email
              </Label>
              <Input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@example.com"
                className="h-10 bg-[#FAF9F6] dark:bg-background"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="login-password" className="text-xs font-medium">
                Password
              </Label>
              <div className="relative">
                <Input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-10 bg-[#FAF9F6] pr-10 dark:bg-background"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2.5 top-2.5 rounded p-0.5 text-muted-foreground hover:text-foreground"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
          </CardContent>

          <CardFooter className="flex flex-col gap-3.5 pt-2">
            <Button
              type="submit"
              className="h-10 w-full gap-2 bg-[#115E3F] text-white hover:bg-[#0D4A31]"
              disabled={submitting}
            >
              {submitting ? "Signing in..." : "Sign In to Workspace"}
              {!submitting ? <ArrowRight className="h-4 w-4" aria-hidden="true" /> : null}
            </Button>

            <p className="text-center text-xs text-muted-foreground">
              Need an analyst account?{" "}
              <Link
                href="/register"
                className="font-medium text-[#115E3F] hover:underline dark:text-emerald-400"
              >
                Create one
              </Link>
            </p>
          </CardFooter>
        </form>
      </Card>
    </AuthSplitLayout>
  );
}

export default function LoginPage(): React.JSX.Element {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-[#FAF9F6] text-sm text-[#4B5058]">
          Loading sign in...
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
