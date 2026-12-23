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

import { ApiClientError, apiFetch, setCsrfToken } from "@/lib/api";

export interface VerificationStatuses {
  email_verified: boolean;
  email_verified_at: string | null;
  identity_review_status: "not_submitted" | "pending" | "approved" | "rejected";
  verified_skills_count: number;
}

export interface WalletSummary {
  balance_minutes: number;
  reserved_minutes: number;
  available_minutes: number;
  updated_at: string;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  display_name: string;
  roles: string[];
  recruiter_approval_status: string;
  statuses: VerificationStatuses;
  wallet: WalletSummary | null;
  csrf_token?: string | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  refresh: () => Promise<AuthUser | null>;
  setAuthenticatedUser: (user: AuthUser | null) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const setAuthenticatedUser = useCallback((nextUser: AuthUser | null) => {
    setUser(nextUser);
    setCsrfToken(nextUser?.csrf_token ?? null);
  }, []);

  const refresh = useCallback(async (): Promise<AuthUser | null> => {
    try {
      const me = await apiFetch<AuthUser>("/auth/me");
      setAuthenticatedUser(me);
      return me;
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 401) {
        setAuthenticatedUser(null);
        return null;
      }
      setAuthenticatedUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, [setAuthenticatedUser]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } finally {
      setAuthenticatedUser(null);
    }
  }, [setAuthenticatedUser]);

  const value = useMemo(
    () => ({ user, loading, refresh, setAuthenticatedUser, logout }),
    [user, loading, refresh, setAuthenticatedUser, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
