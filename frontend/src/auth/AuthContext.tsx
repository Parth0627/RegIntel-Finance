import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { User, UserRole, LoginCredentials, RegisterData } from './types';
import { authClient } from './authClient';

interface AuthContextType {
  user: User | null;
  role: UserRole | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isMockMode: boolean;
  login: (credentials: LoginCredentials, adminOnly?: boolean) => Promise<User>;
  register: (data: RegisterData) => Promise<User>;
  logout: () => Promise<void>;
  switchUser: (role: 'USER' | 'ADMIN') => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const isMockMode = ((import.meta as any).env?.VITE_AUTH_MODE || 'mock') === 'mock';

  const checkAuth = useCallback(async () => {
    try {
      const currentUser = await authClient.me();
      setUser(currentUser);
    } catch {
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const login = async (credentials: LoginCredentials, adminOnly = false): Promise<User> => {
    const session = await authClient.login(credentials, adminOnly);
    setUser(session.user);
    return session.user;
  };

  const register = async (data: RegisterData): Promise<User> => {
    const session = await authClient.register(data);
    setUser(session.user);
    return session.user;
  };

  const logout = async (): Promise<void> => {
    await authClient.logout();
    setUser(null);
  };

  const switchUser = async (targetRole: 'USER' | 'ADMIN'): Promise<void> => {
    const session = await authClient.switchUser(targetRole);
    setUser(session.user);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        role: user ? user.role : null,
        isAuthenticated: !!user,
        isLoading,
        isMockMode,
        login,
        register,
        logout,
        switchUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
