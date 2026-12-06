"""Workspace roles and explicit permission mapping."""

from enum import StrEnum


class WorkspaceRole(StrEnum):
    """Supported roles within a FinPilot workspace."""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class Permission(StrEnum):
    """Fine-grained authorization permissions enforced by backend dependencies."""

    WORKSPACE_READ = "workspace:read"
    WORKSPACE_UPDATE = "workspace:update"
    WORKSPACE_DELETE = "workspace:delete"
    WORKSPACE_TRANSFER_OWNERSHIP = "workspace:transfer_ownership"
    MEMBER_READ = "member:read"
    MEMBER_MANAGE = "member:manage"
    SOURCE_MANAGE = "source:manage"
    MCP_READ = "mcp:read"
    MCP_MANAGE = "mcp:manage"
    MCP_EXECUTE = "mcp:execute"
    PROCESSING_READ = "processing:read"
    PROCESSING_EXECUTE = "processing:execute"
    RESEARCH_READ = "research:read"
    RESEARCH_MANAGE = "research:manage"
    RESEARCH_CANCEL = "research:cancel"
    REPORT_READ = "report:read"
    REPORT_GENERATE = "report:generate"
    REPORT_EXPORT = "report:export"
    REPORT_SHARE = "report:share"
    AGENT_READ = "agent:read"
    AGENT_MANAGE = "agent:manage"
    QUALITY_READ = "quality:read"
    QUALITY_MANAGE = "quality:manage"
    EVALUATION_RUN = "evaluation:run"
    RESOURCE_READ = "resource:read"
    RESOURCE_WRITE = "resource:write"


ROLE_PERMISSIONS: dict[WorkspaceRole, frozenset[Permission]] = {
    WorkspaceRole.OWNER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.WORKSPACE_UPDATE,
            Permission.WORKSPACE_DELETE,
            Permission.WORKSPACE_TRANSFER_OWNERSHIP,
            Permission.MEMBER_READ,
            Permission.MEMBER_MANAGE,
            Permission.SOURCE_MANAGE,
            Permission.MCP_READ,
            Permission.MCP_MANAGE,
            Permission.MCP_EXECUTE,
            Permission.PROCESSING_READ,
            Permission.PROCESSING_EXECUTE,
            Permission.RESEARCH_READ,
            Permission.RESEARCH_MANAGE,
            Permission.RESEARCH_CANCEL,
            Permission.REPORT_READ,
            Permission.REPORT_GENERATE,
            Permission.REPORT_EXPORT,
            Permission.REPORT_SHARE,
            Permission.AGENT_READ,
            Permission.AGENT_MANAGE,
            Permission.QUALITY_READ,
            Permission.QUALITY_MANAGE,
            Permission.EVALUATION_RUN,
            Permission.RESOURCE_READ,
            Permission.RESOURCE_WRITE,
        }
    ),
    WorkspaceRole.ADMIN: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.WORKSPACE_UPDATE,
            Permission.MEMBER_READ,
            Permission.MEMBER_MANAGE,
            Permission.SOURCE_MANAGE,
            Permission.MCP_READ,
            Permission.MCP_MANAGE,
            Permission.MCP_EXECUTE,
            Permission.PROCESSING_READ,
            Permission.PROCESSING_EXECUTE,
            Permission.RESEARCH_READ,
            Permission.RESEARCH_MANAGE,
            Permission.RESEARCH_CANCEL,
            Permission.REPORT_READ,
            Permission.REPORT_GENERATE,
            Permission.REPORT_EXPORT,
            Permission.REPORT_SHARE,
            Permission.AGENT_READ,
            Permission.AGENT_MANAGE,
            Permission.QUALITY_READ,
            Permission.QUALITY_MANAGE,
            Permission.EVALUATION_RUN,
            Permission.RESOURCE_READ,
            Permission.RESOURCE_WRITE,
        }
    ),
    WorkspaceRole.MEMBER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.MEMBER_READ,
            Permission.MCP_READ,
            Permission.MCP_EXECUTE,
            Permission.PROCESSING_READ,
            Permission.PROCESSING_EXECUTE,
            Permission.RESEARCH_READ,
            Permission.RESEARCH_MANAGE,
            Permission.RESEARCH_CANCEL,
            Permission.REPORT_READ,
            Permission.REPORT_GENERATE,
            Permission.REPORT_EXPORT,
            Permission.REPORT_SHARE,
            Permission.AGENT_READ,
            Permission.QUALITY_READ,
            Permission.QUALITY_MANAGE,
            Permission.EVALUATION_RUN,
            Permission.RESOURCE_READ,
            Permission.RESOURCE_WRITE,
        }
    ),
    WorkspaceRole.VIEWER: frozenset(
        {
            Permission.WORKSPACE_READ,
            Permission.MEMBER_READ,
            Permission.MCP_READ,
            Permission.PROCESSING_READ,
            Permission.RESEARCH_READ,
            Permission.AGENT_READ,
            Permission.REPORT_READ,
            Permission.QUALITY_READ,
            Permission.RESOURCE_READ,
        }
    ),
}


def has_permission(role: WorkspaceRole, permission: Permission) -> bool:
    """Return True if the workspace role grants the specified permission."""
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def get_permissions_for_role(role: WorkspaceRole) -> list[str]:
    """Return sorted permission strings granted to a workspace role."""
    return sorted(perm.value for perm in ROLE_PERMISSIONS.get(role, frozenset()))
