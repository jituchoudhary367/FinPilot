"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";

import { registerUnauthorizedHandler } from "@/lib/api-client";
import { fetchCurrentUser, loginAccount, logoutAccount, registerAccount } from "@/services/auth";
import { listWorkspaces } from "@/services/workspaces";
import type { LoginPayload, RegisterPayload, User } from "@/types/auth";
import type { Workspace } from "@/types/workspace";

interface AuthContextValue {
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  loading: boolean;
  sessionExpired: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  refreshSessionData: () => Promise<void>;
  selectWorkspace: (workspaceId: string) => void;
  clearSessionExpired: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const ACTIVE_WORKSPACE_STORAGE_KEY = "finpilot-active-workspace-id";

function readStoredWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(ACTIVE_WORKSPACE_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeStoredWorkspaceId(workspaceId: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (workspaceId) {
      window.localStorage.setItem(ACTIVE_WORKSPACE_STORAGE_KEY, workspaceId);
    } else {
      window.localStorage.removeItem(ACTIVE_WORKSPACE_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export function AuthProvider({ children }: { children: ReactNode }): React.JSX.Element {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [sessionExpired, setSessionExpired] = useState<boolean>(false);

  const loadSessionData = useCallback(async () => {
    setLoading(true);
    try {
      const currentUser = await fetchCurrentUser();
      const accessibleWorkspaces = await listWorkspaces();
      setUser(currentUser);
      setWorkspaces(accessibleWorkspaces);
      setActiveWorkspaceId((prev) => {
        const preferred = prev ?? readStoredWorkspaceId();
        if (preferred && accessibleWorkspaces.some((ws) => ws.id === preferred)) {
          writeStoredWorkspaceId(preferred);
          return preferred;
        }
        const fallback = accessibleWorkspaces[0]?.id ?? null;
        writeStoredWorkspaceId(fallback);
        return fallback;
      });
      setSessionExpired(false);
    } catch {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
      setSessionExpired(true);
    });
    return () => {
      registerUnauthorizedHandler(null);
    };
  }, []);

  useEffect(() => {
    void loadSessionData();
  }, [loadSessionData]);

  const login = useCallback(async (payload: LoginPayload) => {
    const session = await loginAccount(payload);
    setUser(session.user);
    setSessionExpired(false);
    const accessibleWorkspaces = await listWorkspaces();
    setWorkspaces(accessibleWorkspaces);
    const stored = readStoredWorkspaceId();
    const nextWs =
      stored && accessibleWorkspaces.some((ws) => ws.id === stored)
        ? stored
        : (accessibleWorkspaces[0]?.id ?? null);
    setActiveWorkspaceId(nextWs);
    writeStoredWorkspaceId(nextWs);
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const session = await registerAccount(payload);
    setUser(session.user);
    setSessionExpired(false);
    setWorkspaces([]);
    setActiveWorkspaceId(null);
    writeStoredWorkspaceId(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutAccount();
    } finally {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
      writeStoredWorkspaceId(null);
      setSessionExpired(false);
      router.push("/login");
    }
  }, [router]);

  const selectWorkspace = useCallback((workspaceId: string) => {
    setActiveWorkspaceId(workspaceId);
    writeStoredWorkspaceId(workspaceId);
  }, []);

  const clearSessionExpired = useCallback(() => {
    setSessionExpired(false);
  }, []);

  const activeWorkspace = useMemo(
    () => workspaces.find((ws) => ws.id === activeWorkspaceId) ?? workspaces[0] ?? null,
    [workspaces, activeWorkspaceId]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      workspaces,
      activeWorkspace,
      loading,
      sessionExpired,
      login,
      register,
      logout,
      refreshSessionData: loadSessionData,
      selectWorkspace,
      clearSessionExpired,
    }),
    [
      user,
      workspaces,
      activeWorkspace,
      loading,
      sessionExpired,
      login,
      register,
      logout,
      loadSessionData,
      selectWorkspace,
      clearSessionExpired,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
