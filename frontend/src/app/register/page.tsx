"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, CheckCircle2, Circle, Eye, EyeOff } from "lucide-react";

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

export default function RegisterPage(): React.JSX.Element {
  const router = useRouter();
  const { register } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const rules = [
    { label: "10+ characters", met: password.length >= 10 },
    { label: "Uppercase letter", met: /[A-Z]/.test(password) },
    { label: "Lowercase letter", met: /[a-z]/.test(password) },
    { label: "At least one digit", met: /\d/.test(password) },
  ];

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      await register({ full_name: fullName, email, password });
      router.push("/workspaces");
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to complete registration right now."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthSplitLayout
      eyebrow="Analyst Onboarding"
      headline="Create an institutional research identity."
      subheadline="Provision isolated workspaces, govern approved financial data tools, and launch evidence-grounded multi-agent workflows."
    >
      <Card className="border-stone-200/90 bg-white shadow-[0_12px_36px_-18px_rgba(20,21,23,0.12)] dark:border-border dark:bg-card">
        <CardHeader className="space-y-1.5">
          <CardTitle className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
            Create FinPilot Account
          </CardTitle>
          <CardDescription className="text-xs leading-relaxed">
            Register an identity to create or collaborate inside tenant-isolated workspaces.
          </CardDescription>
        </CardHeader>

        <form onSubmit={(e) => void handleSubmit(e)}>
          <CardContent className="space-y-4">
            {error ? <Alert variant="destructive">{error}</Alert> : null}

            <div className="space-y-1.5">
              <Label htmlFor="register-name" className="text-xs font-medium">
                Full Name
              </Label>
              <Input
                id="register-name"
                type="text"
                autoComplete="name"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Morgan"
                className="h-10 bg-[#FAF9F6] dark:bg-background"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="register-email" className="text-xs font-medium">
                Work Email
              </Label>
              <Input
                id="register-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="alex@example.com"
                className="h-10 bg-[#FAF9F6] dark:bg-background"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="register-password" className="text-xs font-medium">
                Password
              </Label>
              <div className="relative">
                <Input
                  id="register-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  required
                  minLength={10}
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

              <div className="grid grid-cols-2 gap-1.5 pt-1.5">
                {rules.map((r) => (
                  <div
                    key={r.label}
                    className={`flex items-center gap-1.5 font-mono text-[11px] ${
                      r.met
                        ? "text-[#115E3F] dark:text-emerald-400"
                        : "text-[#4B5058] dark:text-muted-foreground"
                    }`}
                  >
                    {r.met ? (
                      <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
                    ) : (
                      <Circle className="h-3 w-3 shrink-0 opacity-50" aria-hidden="true" />
                    )}
                    <span>{r.label}</span>
                  </div>
                ))}
              </div>
            </div>
          </CardContent>

          <CardFooter className="flex flex-col gap-3.5 pt-2">
            <Button
              type="submit"
              className="h-10 w-full gap-2 bg-[#115E3F] text-white hover:bg-[#0D4A31]"
              disabled={submitting}
            >
              {submitting ? "Creating account..." : "Create Analyst Account"}
              {!submitting ? <ArrowRight className="h-4 w-4" aria-hidden="true" /> : null}
            </Button>

            <p className="text-center text-xs text-muted-foreground">
              Already registered?{" "}
              <Link
                href="/login"
                className="font-medium text-[#115E3F] hover:underline dark:text-emerald-400"
              >
                Sign in
              </Link>
            </p>
          </CardFooter>
        </form>
      </Card>
    </AuthSplitLayout>
  );
}
