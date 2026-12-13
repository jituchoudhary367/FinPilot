"use client";

import React, { useState, type FormEvent } from "react";
import { KeyRound, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { formatDateTime } from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiClientError } from "@/lib/api-client";
import { changeAccountPassword } from "@/services/auth";

function AccountContent(): React.JSX.Element {
  const { user, workspaces, logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handlePasswordSubmit(e: FormEvent<HTMLFormElement>): Promise<void> {
    e.preventDefault();
    setError(null);

    if (newPassword.length < 10) {
      setError("New password must be at least 10 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await changeAccountPassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      toast.success("Password updated. Please sign in again with your new password.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      await logout();
    } catch (err) {
      const msg =
        err instanceof ApiClientError ? err.message : "Failed to update account password.";
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Account &amp; Security
        </h1>
        <p className="text-sm text-muted-foreground">
          Inspect your analyst profile, workspace memberships, and update your session credentials.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              Analyst Identity
            </CardTitle>
            <CardDescription>Server-verified profile attributes and status.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {user ? (
              <>
                <div className="flex items-center justify-between border-b pb-2">
                  <span className="text-muted-foreground">Full Name</span>
                  <span className="font-medium text-foreground">{user.full_name}</span>
                </div>
                <div className="flex items-center justify-between border-b pb-2">
                  <span className="text-muted-foreground">Email</span>
                  <span className="font-mono text-xs text-foreground">{user.email}</span>
                </div>
                <div className="flex items-center justify-between border-b pb-2">
                  <span className="text-muted-foreground">Account Status</span>
                  <Badge variant="outline" className="capitalize">
                    {user.status}
                  </Badge>
                </div>
                <div className="flex items-center justify-between border-b pb-2">
                  <span className="text-muted-foreground">Created</span>
                  <span className="text-xs text-muted-foreground">
                    {formatDateTime(user.created_at)}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Workspaces</span>
                  <span className="font-mono text-xs font-semibold tabular-nums">
                    {workspaces.length}
                  </span>
                </div>
              </>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="h-4 w-4 text-primary" aria-hidden="true" />
              Change Password
            </CardTitle>
            <CardDescription>
              Rotating your password revokes all existing sessions across devices.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handlePasswordSubmit(e)} className="space-y-4">
              {error ? <Alert variant="destructive">{error}</Alert> : null}
              <div className="space-y-1.5">
                <Label htmlFor="current-password">Current Password</Label>
                <Input
                  id="current-password"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="new-password">New Password</Label>
                <Input
                  id="new-password"
                  type="password"
                  required
                  minLength={10}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="confirm-password">Confirm New Password</Label>
                <Input
                  id="confirm-password"
                  type="password"
                  required
                  minLength={10}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
              <Button type="submit" disabled={submitting} className="w-full">
                {submitting ? "Updating Credentials..." : "Update Password"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export default function AccountPage(): React.JSX.Element {
  return (
    <RequireAuth>
      <AppShell>
        <AccountContent />
      </AppShell>
    </RequireAuth>
  );
}
