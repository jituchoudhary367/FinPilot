"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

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
import {
  addWorkspaceMember,
  deactivateWorkspace,
  getWorkspace,
  listWorkspaceMembers,
  removeWorkspaceMember,
  transferWorkspaceOwnership,
  updateWorkspace,
  updateWorkspaceMemberRole,
} from "@/services/workspaces";
import type { Workspace, WorkspaceMember, WorkspaceRole } from "@/types/workspace";

const ASSIGNABLE_ROLES: Array<Exclude<WorkspaceRole, "owner">> = ["admin", "member", "viewer"];

function WorkspaceSettingsContent(): React.JSX.Element {
  const params = useParams<{ workspaceId: string }>();
  const router = useRouter();
  const workspaceId = params.workspaceId;
  const { user, refreshSessionData, selectWorkspace } = useAuth();

  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [accessError, setAccessError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [editName, setEditName] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [savingSettings, setSavingSettings] = useState(false);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<Exclude<WorkspaceRole, "owner">>("member");
  const [addingMember, setAddingMember] = useState(false);

  const [newOwnerId, setNewOwnerId] = useState("");
  const [transferring, setTransferring] = useState(false);

  const loadWorkspaceData = useCallback(async () => {
    setLoading(true);
    setAccessError(null);
    try {
      const [ws, memberList] = await Promise.all([
        getWorkspace(workspaceId),
        listWorkspaceMembers(workspaceId),
      ]);
      setWorkspace(ws);
      setMembers(memberList);
      setEditName(ws.name);
      setEditDescription(ws.description ?? "");
      selectWorkspace(ws.id);
    } catch (err) {
      setAccessError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load workspace settings or access denied."
      );
    } finally {
      setLoading(false);
    }
  }, [workspaceId, selectWorkspace]);

  useEffect(() => {
    void loadWorkspaceData();
  }, [loadWorkspaceData]);

  if (loading) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading workspace settings">
        <div className="h-7 w-64 animate-pulse rounded bg-muted" />
        <div className="h-44 w-full animate-pulse rounded-xl bg-muted" />
      </div>
    );
  }

  if (accessError || !workspace) {
    return (
      <Card className="mx-auto max-w-lg border-destructive/40">
        <CardHeader>
          <CardTitle className="text-destructive">Workspace Access Denied</CardTitle>
          <CardDescription>
            {accessError ?? "You do not have permission to view this workspace."}
          </CardDescription>
        </CardHeader>
        <CardFooter>
          <Link href="/workspaces">
            <Button variant="outline">Back to Workspaces</Button>
          </Link>
        </CardFooter>
      </Card>
    );
  }

  const canUpdateWorkspace = workspace.permissions.includes("workspace:update");
  const canDeleteWorkspace = workspace.permissions.includes("workspace:delete");
  const canManageMembers = workspace.permissions.includes("member:manage");
  const canTransferOwnership = workspace.permissions.includes("workspace:transfer_ownership");
  const transferableCandidates = members.filter((m) => m.user_id !== user?.id);

  async function handleSaveSettings(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setActionError(null);
    setActionMessage(null);
    setSavingSettings(true);
    try {
      const updated = await updateWorkspace(workspaceId, {
        name: editName,
        description: editDescription.trim() || null,
      });
      setWorkspace(updated);
      await refreshSessionData();
      setActionMessage("Workspace settings updated.");
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update settings.");
    } finally {
      setSavingSettings(false);
    }
  }

  async function handleAddMember(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setActionError(null);
    setActionMessage(null);
    setAddingMember(true);
    try {
      await addWorkspaceMember(workspaceId, { email: inviteEmail, role: inviteRole });
      setInviteEmail("");
      await loadWorkspaceData();
      setActionMessage("Workspace member added.");
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to add member.");
    } finally {
      setAddingMember(false);
    }
  }

  async function handleRoleChange(
    targetUserId: string,
    role: Exclude<WorkspaceRole, "owner">
  ): Promise<void> {
    setActionError(null);
    setActionMessage(null);
    try {
      await updateWorkspaceMemberRole(workspaceId, targetUserId, { role });
      await loadWorkspaceData();
      setActionMessage("Member role updated.");
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to update role.");
    }
  }

  async function handleRemoveMember(targetUserId: string): Promise<void> {
    setActionError(null);
    setActionMessage(null);
    try {
      await removeWorkspaceMember(workspaceId, targetUserId);
      if (targetUserId === user?.id) {
        await refreshSessionData();
        router.push("/workspaces");
        return;
      }
      await loadWorkspaceData();
      setActionMessage("Member removed from workspace.");
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to remove member.");
    }
  }

  async function handleTransferOwnership(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (!newOwnerId) return;
    setActionError(null);
    setActionMessage(null);
    setTransferring(true);
    try {
      await transferWorkspaceOwnership(workspaceId, { new_owner_user_id: newOwnerId });
      setNewOwnerId("");
      await Promise.all([loadWorkspaceData(), refreshSessionData()]);
      setActionMessage("Workspace ownership transferred.");
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Failed to transfer ownership.");
    } finally {
      setTransferring(false);
    }
  }

  async function handleDeactivate(): Promise<void> {
    setActionError(null);
    try {
      await deactivateWorkspace(workspaceId);
      await refreshSessionData();
      router.push("/workspaces");
    } catch (err) {
      setActionError(
        err instanceof ApiClientError ? err.message : "Failed to deactivate workspace."
      );
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight">{workspace.name}</h1>
            <Badge variant="secondary" className="capitalize">
              {workspace.current_user_role}
            </Badge>
          </div>
          <p className="font-mono text-xs text-muted-foreground">/{workspace.slug}</p>
        </div>
        <Link href="/workspaces">
          <Button variant="outline" size="sm">
            All Workspaces
          </Button>
        </Link>
      </div>

      {actionError ? (
        <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive">
          {actionError}
        </div>
      ) : null}
      {actionMessage ? (
        <div className="rounded-md border border-primary/40 bg-primary/10 p-3 text-xs">
          {actionMessage}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Workspace Settings</CardTitle>
            <CardDescription>
              {canUpdateWorkspace
                ? "Update general metadata for this workspace."
                : "Read-only view (Owner or Admin role required to edit)."}
            </CardDescription>
          </CardHeader>
          <form onSubmit={(e) => void handleSaveSettings(e)}>
            <CardContent className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="edit-ws-name">Name</Label>
                <Input
                  id="edit-ws-name"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  disabled={!canUpdateWorkspace}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="edit-ws-desc">Description</Label>
                <Input
                  id="edit-ws-desc"
                  value={editDescription}
                  onChange={(e) => setEditDescription(e.target.value)}
                  disabled={!canUpdateWorkspace}
                />
              </div>
            </CardContent>
            {canUpdateWorkspace ? (
              <CardFooter>
                <Button type="submit" disabled={savingSettings}>
                  {savingSettings ? "Saving..." : "Save settings"}
                </Button>
              </CardFooter>
            ) : null}
          </form>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Workspace Members ({members.length})</CardTitle>
            <CardDescription>
              {canManageMembers
                ? "Add registered users and manage non-owner roles."
                : "Active collaborators in this workspace."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {canManageMembers ? (
              <form
                onSubmit={(e) => void handleAddMember(e)}
                className="flex flex-wrap items-end gap-2 border-b pb-4"
              >
                <div className="min-w-[180px] flex-1 space-y-1">
                  <Label htmlFor="invite-email">Existing user email</Label>
                  <Input
                    id="invite-email"
                    type="email"
                    required
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    placeholder="colleague@example.com"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="invite-role">Role</Label>
                  <select
                    id="invite-role"
                    value={inviteRole}
                    onChange={(e) =>
                      setInviteRole(e.target.value as Exclude<WorkspaceRole, "owner">)
                    }
                    className="h-9 rounded-md border border-input bg-background px-2 text-sm"
                  >
                    {ASSIGNABLE_ROLES.map((role) => (
                      <option key={role} value={role}>
                        {role}
                      </option>
                    ))}
                  </select>
                </div>
                <Button type="submit" size="sm" disabled={addingMember}>
                  {addingMember ? "Adding..." : "Add"}
                </Button>
              </form>
            ) : null}

            <ul className="space-y-2">
              {members.map((member) => {
                const isSelf = member.user_id === user?.id;
                const isOwner = member.role === "owner";
                return (
                  <li
                    key={member.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2.5 text-sm"
                  >
                    <div>
                      <p className="font-medium">
                        {member.full_name} {isSelf ? "(You)" : ""}
                      </p>
                      <p className="text-xs text-muted-foreground">{member.email}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {canManageMembers && !isOwner && !isSelf ? (
                        <select
                          aria-label={`Role for ${member.email}`}
                          value={member.role}
                          onChange={(e) =>
                            void handleRoleChange(
                              member.user_id,
                              e.target.value as Exclude<WorkspaceRole, "owner">
                            )
                          }
                          className="h-8 rounded-md border border-input bg-background px-2 text-xs capitalize"
                        >
                          {ASSIGNABLE_ROLES.map((role) => (
                            <option key={role} value={role}>
                              {role}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <Badge variant="outline" className="capitalize">
                          {member.role}
                        </Badge>
                      )}

                      {!isOwner && (canManageMembers || isSelf) ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void handleRemoveMember(member.user_id)}
                        >
                          {isSelf ? "Leave" : "Remove"}
                        </Button>
                      ) : null}
                    </div>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>
      </div>

      {canTransferOwnership || canDeleteWorkspace ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {canTransferOwnership ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Transfer Ownership</CardTitle>
                <CardDescription>
                  Transfer full Owner privileges to another active workspace member. You will be
                  demoted to Admin.
                </CardDescription>
              </CardHeader>
              <form onSubmit={(e) => void handleTransferOwnership(e)}>
                <CardContent className="space-y-3">
                  {transferableCandidates.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      Add another member to this workspace before transferring ownership.
                    </p>
                  ) : (
                    <div className="space-y-1.5">
                      <Label htmlFor="new-owner-select">New Owner</Label>
                      <select
                        id="new-owner-select"
                        value={newOwnerId}
                        onChange={(e) => setNewOwnerId(e.target.value)}
                        required
                        className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                      >
                        <option value="">Select a member...</option>
                        {transferableCandidates.map((m) => (
                          <option key={m.user_id} value={m.user_id}>
                            {m.full_name} ({m.email}) — {m.role}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </CardContent>
                <CardFooter>
                  <Button
                    type="submit"
                    variant="outline"
                    disabled={transferring || transferableCandidates.length === 0}
                  >
                    {transferring ? "Transferring..." : "Transfer ownership"}
                  </Button>
                </CardFooter>
              </form>
            </Card>
          ) : null}

          {canDeleteWorkspace ? (
            <Card className="border-destructive/40">
              <CardHeader>
                <CardTitle className="text-base text-destructive">Deactivate Workspace</CardTitle>
                <CardDescription>
                  Deactivates this workspace for all members while preserving security audit logs.
                </CardDescription>
              </CardHeader>
              <CardFooter>
                <Button variant="destructive" onClick={() => void handleDeactivate()}>
                  Deactivate workspace
                </Button>
              </CardFooter>
            </Card>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export default function WorkspaceSettingsPage(): React.JSX.Element {
  return (
    <RequireAuth>
      <AppShell>
        <WorkspaceSettingsContent />
      </AppShell>
    </RequireAuth>
  );
}
