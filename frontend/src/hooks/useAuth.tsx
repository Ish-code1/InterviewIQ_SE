import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { getAuthToken, registerUnauthorizedHandler, setAuthToken } from '../api/client';
import { authApi } from '../api/endpoints';
import type { User } from '../types/api';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(Boolean(getAuthToken()));

  const clearSession = useCallback(() => {
    setAuthToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(clearSession);
    if (!getAuthToken()) {
      setLoading(false);
      return;
    }
    authApi
      .me()
      .then(setUser)
      .catch(clearSession)
      .finally(() => setLoading(false));
  }, [clearSession]);

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    setAuthToken(res.access_token);
    const me = await authApi.me();
    setUser(me);
  };

  const register = async (email: string, password: string, name: string) => {
    await authApi.register({ email, password, name });
    await login(email, password);
  };

  const logout = async () => {
    try {
      if (getAuthToken()) {
        await authApi.logout();
      }
    } finally {
      clearSession();
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
