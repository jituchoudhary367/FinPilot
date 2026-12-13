"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth/auth-provider";
import { AppShell } from "@/components/layout/app-shell";
import { RequireAuth } from "@/components/auth/require-auth";
import { Badge } from "@/components/ui/badge";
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
import { changeAccountPassword } from "@/services/auth";
import { createWorkspace } from "@/services/workspaces";

function WorkspacesContent(): React.JSX.Element {
  const router = useRouter();
  const { user, workspaces, activeWorkspace, selectWorkspace, refreshSessionData } = useAuth();

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordFeedback, setPasswordFeedback] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [changingPassword, setChangingPassword] = useState(false);

  async function handleCreateWorkspace(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setCreateError(null);
    setCreating(true);
    try {
      const created = await createWorkspace({
        name,
        slug: slug.trim() || undefined,
        description: description.trim() || undefined,
      });
      setName("");
      setSlug("");
      setDescription("");
      await refreshSessionData();
      selectWorkspace(created.id);
      router.push(`/workspaces/${created.id}/settings`);
    } catch (err) {
      setCreateError(err instanceof ApiClientError ? err.message : "Failed to create workspace.");
    } finally {
      setCreating(false);
    }
  }

  async function handleChangePassword(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setPasswordError(null);
    setPasswordFeedback(null);
    setChangingPassword(true);
    try {
      const res = await changeAccountPassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setPasswordFeedback(res.message);
      setCurrentPassword("");
      setNewPassword("");
      router.push("/login");
    } catch (err) {
      setPasswordError(err instanceof ApiClientError ? err.message : "Unable to update password.");
    } finally {
      setChangingPassword(false);
    }
  }

  return (
    <div className="space-y-8">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Workspaces</h1>
          <p className="text-sm text-muted-foreground">
            Signed in as {user?.full_name} ({user?.email}). Select or create a tenant workspace.
          </p>
        </div>
        {activeWorkspace ? (
          <Badge variant="outline">
            Active: {activeWorkspace.name} ({activeWorkspace.current_user_role})
          </Badge>
        ) : null}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-4">
          <h2 className="text-lg font-semibold">Your Accessible Workspaces</h2>
          {workspaces.length === 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">No workspaces yet</CardTitle>
                <CardDescription>
                  Create your first workspace to manage members, roles, and future research runs.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
            <div className="space-y-3">
              {workspaces.map((ws) => (
                <Card
                  key={ws.id}
                  className={
                    activeWorkspace?.id === ws.id ? "border-primary/60 shadow-sm" : undefined
                  }
                >
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between gap-2">
                      <CardTitle className="text-base">{ws.name}</CardTitle>
                      <Badge variant="secondary" className="capitalize">
                        {ws.current_user_role}
                      </Badge>
                    </div>
                    <CardDescription className="font-mono text-xs">/{ws.slug}</CardDescription>
                  </CardHeader>
                  {ws.description ? (
                    <CardContent className="pb-3 text-sm text-muted-foreground">
                      {ws.description}
                    </CardContent>
                  ) : null}
                  <CardFooter className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Button
                        variant={activeWorkspace?.id === ws.id ? "default" : "outline"}
                        size="sm"
                        onClick={() => selectWorkspace(ws.id)}
                      >
                        {activeWorkspace?.id === ws.id ? "Selected" : "Select"}
                      </Button>
                      <Link href="/overview" onClick={() => selectWorkspace(ws.id)}>
                        <Button variant="outline" size="sm">
                          Open Overview
                        </Button>
                      </Link>
                    </div>
                    <Link href={`/workspaces/${ws.id}/settings`}>
                      <Button variant="ghost" size="sm">
                        Settings &amp; Members
                      </Button>
                    </Link>
                  </CardFooter>
                </Card>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Create Workspace</CardTitle>
              <CardDescription>
                You will be assigned as the initial Owner of the new workspace.
              </CardDescription>
            </CardHeader>
            <form onSubmit={(e) => void handleCreateWorkspace(e)}>
              <CardContent className="space-y-3">
                {createError ? (
                  <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                    {createError}
                  </div>
                ) : null}
                <div className="space-y-1.5">
                  <Label htmlFor="ws-name">Workspace name</Label>
                  <Input
                    id="ws-name"
                    required
                    minLength={2}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Equities Research Desk"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ws-slug">Slug (optional)</Label>
                  <Input
                    id="ws-slug"
                    value={slug}
                    onChange={(e) => setSlug(e.target.value)}
                    placeholder="equities-research-desk"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ws-description">Description (optional)</Label>
                  <Input
                    id="ws-description"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Institutional equity coverage workspace"
                  />
                </div>
              </CardContent>
              <CardFooter>
                <Button type="submit" disabled={creating}>
                  {creating ? "Creating..." : "Create workspace"}
                </Button>
              </CardFooter>
            </form>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Security: Change Password</CardTitle>
              <CardDescription>
                Updating your password revokes all active sessions and requires re-login.
              </CardDescription>
            </CardHeader>
            <form onSubmit={(e) => void handleChangePassword(e)}>
              <CardContent className="space-y-3">
                {passwordError ? (
                  <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
                    {passwordError}
                  </div>
                ) : null}
                {passwordFeedback ? (
                  <div className="rounded-md border border-primary/40 bg-primary/10 p-3 text-xs">
                    {passwordFeedback}
                  </div>
                ) : null}
                <div className="space-y-1.5">
                  <Label htmlFor="current-pw">Current password</Label>
                  <Input
                    id="current-pw"
                    type="password"
                    required
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="new-pw">New password</Label>
                  <Input
                    id="new-pw"
                    type="password"
                    required
                    minLength={10}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                  />
                </div>
              </CardContent>
              <CardFooter>
                <Button type="submit" variant="outline" disabled={changingPassword}>
                  {changingPassword ? "Updating..." : "Change password"}
                </Button>
              </CardFooter>
            </form>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function WorkspacesPage(): React.JSX.Element {
  return (
    <RequireAuth>
      <AppShell>
        <WorkspacesContent />
      </AppShell>
    </RequireAuth>
  );
}
