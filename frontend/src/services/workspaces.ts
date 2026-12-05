import { apiRequest } from "@/lib/api-client";
import type { MessageResponse } from "@/types/auth";
import type {
  OwnershipTransferPayload,
  Workspace,
  WorkspaceCreatePayload,
  WorkspaceMember,
  WorkspaceMemberAddPayload,
  WorkspaceMemberRoleUpdatePayload,
  WorkspaceUpdatePayload,
} from "@/types/workspace";

export function listWorkspaces(): Promise<Workspace[]> {
  return apiRequest<Workspace[]>("/workspaces", {
    method: "GET",
    cache: "no-store",
  });
}

export function createWorkspace(payload: WorkspaceCreatePayload): Promise<Workspace> {
  return apiRequest<Workspace>("/workspaces", {
    method: "POST",
    body: payload,
  });
}

export function getWorkspace(workspaceId: string): Promise<Workspace> {
  return apiRequest<Workspace>(`/workspaces/${workspaceId}`, {
    method: "GET",
    cache: "no-store",
  });
}

export function updateWorkspace(
  workspaceId: string,
  payload: WorkspaceUpdatePayload
): Promise<Workspace> {
  return apiRequest<Workspace>(`/workspaces/${workspaceId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deactivateWorkspace(workspaceId: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(`/workspaces/${workspaceId}`, {
    method: "DELETE",
  });
}

export function listWorkspaceMembers(workspaceId: string): Promise<WorkspaceMember[]> {
  return apiRequest<WorkspaceMember[]>(`/workspaces/${workspaceId}/members`, {
    method: "GET",
    cache: "no-store",
  });
}

export function addWorkspaceMember(
  workspaceId: string,
  payload: WorkspaceMemberAddPayload
): Promise<WorkspaceMember> {
  return apiRequest<WorkspaceMember>(`/workspaces/${workspaceId}/members`, {
    method: "POST",
    body: payload,
  });
}

export function updateWorkspaceMemberRole(
  workspaceId: string,
  userId: string,
  payload: WorkspaceMemberRoleUpdatePayload
): Promise<WorkspaceMember> {
  return apiRequest<WorkspaceMember>(`/workspaces/${workspaceId}/members/${userId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function removeWorkspaceMember(
  workspaceId: string,
  userId: string
): Promise<MessageResponse> {
  return apiRequest<MessageResponse>(`/workspaces/${workspaceId}/members/${userId}`, {
    method: "DELETE",
  });
}

export function transferWorkspaceOwnership(
  workspaceId: string,
  payload: OwnershipTransferPayload
): Promise<Workspace> {
  return apiRequest<Workspace>(`/workspaces/${workspaceId}/transfer-ownership`, {
    method: "POST",
    body: payload,
  });
}
