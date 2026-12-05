export type WorkspaceRole = "owner" | "admin" | "member" | "viewer";

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  owner_id: string;
  status: string;
  current_user_role: WorkspaceRole;
  permissions: string[];
  created_at: string;
  updated_at: string;
}

export interface WorkspaceCreatePayload {
  name: string;
  slug?: string;
  description?: string;
}

export interface WorkspaceUpdatePayload {
  name?: string;
  description?: string | null;
}

export interface WorkspaceMember {
  id: string;
  workspace_id: string;
  user_id: string;
  full_name: string;
  email: string;
  role: WorkspaceRole;
  status: string;
  joined_at: string;
}

export interface WorkspaceMemberAddPayload {
  email: string;
  role: Exclude<WorkspaceRole, "owner">;
}

export interface WorkspaceMemberRoleUpdatePayload {
  role: Exclude<WorkspaceRole, "owner">;
}

export interface OwnershipTransferPayload {
  new_owner_user_id: string;
}
