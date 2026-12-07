import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import type { DemoAccount, User } from '../types';

interface AuthContextValue {
  user: User | null;
  demoMode: boolean;
  demoAccounts: DemoAccount[];
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  demoSwitch: (email: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const session = await api.getMe();
        if (!active) return;
        setUser(session.user);
        setDemoMode(session.demo_mode);
        setDemoAccounts(session.demo_accounts);
      } catch {
        try {
          const cfg = await api.getAuthConfig();
          if (!active) return;
          setDemoMode(cfg.demo_mode);
          setDemoAccounts(cfg.demo_accounts);
        } catch {
          // ignore initial config failure
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const session = await api.login(email, password);
    setUser(session.user);
    setDemoMode(session.demo_mode);
    setDemoAccounts(session.demo_accounts);
  }, []);

  const demoSwitch = useCallback(async (email: string) => {
    const session = await api.demoSwitch(email);
    setUser(session.user);
    setDemoMode(session.demo_mode);
    setDemoAccounts(session.demo_accounts);
  }, []);

  const logout = useCallback(async () => {
    await api.logout();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, demoMode, demoAccounts, loading, login, demoSwitch, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
