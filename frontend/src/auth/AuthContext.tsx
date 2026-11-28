import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { configureAuthHandlers, setAccessToken } from '../api/http';
import { authClient } from './authClient';
import { AuthSession, User, UserRole } from './types';

interface AuthContextType {
  user: User | null;
  role: UserRole | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  /** Applies a session returned by another call (for example change-password). */
  adoptSession: (session: AuthSession) => void;
  refreshUser: () => Promise<void>;
  /** Clears the local session without calling the API (after account deletion). */
  clearSession: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

/** Renew this many milliseconds before the access token expires. */
const REFRESH_EARLY_MS = 60_000;

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const timer = useRef<number | null>(null);

  const clearTimer = () => {
    if (timer.current !== null) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
  };

  const clearSession = useCallback(() => {
    clearTimer();
    setAccessToken(null);
    setUser(null);
  }, []);

  // Defined below; scheduled refresh calls through this ref to avoid a dependency cycle.
  const refreshRef = useRef<() => Promise<string | null>>(async () => null);

  const adoptSession = useCallback((session: AuthSession) => {
    setAccessToken(session.accessToken);
    setUser(session.user);
    clearTimer();
    const delay = new Date(session.expiresAt).getTime() - Date.now() - REFRESH_EARLY_MS;
    timer.current = window.setTimeout(() => {
      void refreshRef.current();
    }, Math.max(delay, 5_000));
  }, []);

  const refresh = useCallback(async (): Promise<string | null> => {
    try {
      const session = await authClient.refresh();
      adoptSession(session);
      return session.accessToken;
    } catch {
      clearSession();
      return null;
    }
  }, [adoptSession, clearSession]);

  refreshRef.current = refresh;

  useEffect(() => {
    configureAuthHandlers(refresh, clearSession);
    // Restore the session from the refresh cookie on page load
    refresh().finally(() => setIsLoading(false));
    return clearTimer;
  }, [refresh, clearSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      const session = await authClient.login(email, password);
      adoptSession(session);
      return session.user;
    },
    [adoptSession],
  );

  const logout = useCallback(async () => {
    try {
      await authClient.logout();
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const refreshUser = useCallback(async () => {
    setUser(await authClient.me());
  }, []);

  const value = useMemo<AuthContextType>(
    () => ({
      user,
      role: user ? user.role : null,
      isAuthenticated: !!user,
      isLoading,
      login,
      logout,
      adoptSession,
      refreshUser,
      clearSession,
    }),
    [user, isLoading, login, logout, adoptSession, refreshUser, clearSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
