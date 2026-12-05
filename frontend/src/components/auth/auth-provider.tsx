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
        if (prev && accessibleWorkspaces.some((ws) => ws.id === prev)) {
          return prev;
        }
        return accessibleWorkspaces[0]?.id ?? null;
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
    setActiveWorkspaceId(accessibleWorkspaces[0]?.id ?? null);
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const session = await registerAccount(payload);
    setUser(session.user);
    setSessionExpired(false);
    setWorkspaces([]);
    setActiveWorkspaceId(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutAccount();
    } finally {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
      setSessionExpired(false);
      router.push("/login");
    }
  }, [router]);

  const selectWorkspace = useCallback((workspaceId: string) => {
    setActiveWorkspaceId(workspaceId);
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
