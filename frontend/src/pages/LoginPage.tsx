import React, { useState } from 'react';
import { ArrowRight, Lock, Shield } from 'lucide-react';
import { ApiError } from '../api/client';
import { DepartmentBadge } from '../components/DepartmentBadge';
import { useAuth } from '../context/AuthContext';

export const LoginPage: React.FC = () => {
  const { login, demoSwitch, demoMode, demoAccounts } = useAuth();
  const [email, setEmail] = useState('admin@northstar.demo');
  const [password, setPassword] = useState('DemoPassword123!');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickDemo = async (demoEmail: string) => {
    setError(null);
    setSubmitting(true);
    try {
      await demoSwitch(demoEmail);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Unable to switch demo account.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F8FAFC] px-4 py-12">
      <div className="w-full max-w-md">
        {/* Brand */}
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-[#0F172A] text-white shadow-sm">
            <Shield className="h-5 w-5" />
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-[#0F172A]">
            Sign in to VaultRAG
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Northstar Manufacturing — Private Enterprise Knowledge Base
          </p>
        </div>

        {/* Sign-in card */}
        <div className="rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] p-6 shadow-sm">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="email"
                className="mb-1.5 block text-xs font-medium text-[#0F172A]"
              >
                Work Email
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@northstar.demo"
                className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-slate-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-1.5 block text-xs font-medium text-[#0F172A]"
              >
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3.5 py-2 text-sm text-[#0F172A] placeholder:text-slate-400 focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-blue-500/15"
              />
            </div>

            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#2563EB] px-4 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:opacity-60"
            >
              <span>{submitting ? 'Signing in...' : 'Sign in'}</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {demoMode && demoAccounts.length > 0 && (
            <div className="mt-6 border-t border-[#E2E8F0] pt-5">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-xs font-medium text-[#64748B]">
                  Quick Demo Access (RBAC Roles)
                </span>
                <span className="font-mono text-[11px] text-[#64748B]">DEMO_MODE</span>
              </div>
              <div className="space-y-2">
                {demoAccounts.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    disabled={submitting}
                    onClick={() => handleQuickDemo(acc.email)}
                    className="flex w-full flex-col gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 text-left transition hover:border-slate-300 hover:bg-slate-100/70"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#0F172A]">
                        {acc.full_name}
                      </span>
                      <span className="font-mono text-[11px] text-[#64748B]">{acc.email}</span>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {acc.allowed_departments.map((d) => (
                        <DepartmentBadge key={d} value={d} />
                      ))}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        <p className="mt-6 flex items-center justify-center gap-1.5 text-xs text-[#64748B]">
          <Lock className="h-3.5 w-3.5" />
          <span>Department-level RBAC enforced in PostgreSQL &amp; pgvector</span>
        </p>
      </div>
    </div>
  );
};
