import React, { useState } from 'react';
import {
  FileText,
  LogOut,
  Menu,
  Search,
  Shield,
  SlidersHorizontal,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { DepartmentBadge } from './DepartmentBadge';

export type NavTab = 'workspace' | 'documents' | 'admin';

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({ activeTab, onSelectTab, children }) => {
  const { user, demoMode, demoAccounts, demoSwitch, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [switching, setSwitching] = useState<string | null>(null);

  if (!user) return null;

  const navItems: { id: NavTab; label: string; icon: React.FC<{ className?: string }> }[] = [
    { id: 'workspace', label: 'Knowledge Q&A', icon: Search },
    { id: 'documents', label: 'Documents', icon: FileText },
  ];
  if (user.role === 'admin') {
    navItems.push({ id: 'admin', label: 'Admin Console', icon: SlidersHorizontal });
  }

  const handleDemoSwitch = async (email: string) => {
    if (email === user.email || switching) return;
    setSwitching(email);
    try {
      await demoSwitch(email);
      if (email !== 'admin@northstar.demo' && activeTab === 'admin') {
        onSelectTab('workspace');
      }
    } finally {
      setSwitching(null);
      setMobileOpen(false);
    }
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#FFFFFF]">
      {/* Brand header */}
      <div className="flex h-14 items-center justify-between border-b border-[#E2E8F0] px-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#0F172A] text-white">
            <Shield className="h-4 w-4" />
          </div>
          <div className="leading-tight">
            <div className="text-sm font-semibold tracking-tight text-[#0F172A]">VaultRAG</div>
            <div className="text-[11px] text-[#64748B]">Northstar Mfg.</div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded-md p-1 text-[#64748B] hover:bg-slate-100 md:hidden"
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 px-3 py-4">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectTab(item.id);
                setMobileOpen(false);
              }}
              className={`flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition ${
                active
                  ? 'bg-slate-100 text-[#0F172A]'
                  : 'text-[#64748B] hover:bg-slate-50 hover:text-[#0F172A]'
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? 'text-[#2563EB]' : 'text-[#64748B]'}`} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Subtle Demo Role Switcher */}
      {demoMode && demoAccounts.length > 0 && (
        <div className="mx-3 mb-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              Demo Role Switch
            </span>
            <span className="rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-[#2563EB]">
              RBAC
            </span>
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            {demoAccounts.map((acc) => {
              const isCurrent = acc.email === user.email;
              const shortLabel =
                acc.role === 'engineering'
                  ? 'Engineering'
                  : acc.role.charAt(0).toUpperCase() + acc.role.slice(1);
              return (
                <button
                  key={acc.email}
                  type="button"
                  disabled={switching !== null}
                  onClick={() => handleDemoSwitch(acc.email)}
                  className={`rounded-md px-2 py-1.5 text-xs font-medium transition text-left truncate border ${
                    isCurrent
                      ? 'border-[#2563EB] bg-[#2563EB] text-white'
                      : 'border-[#E2E8F0] bg-white text-[#0F172A] hover:border-slate-300 hover:bg-slate-50'
                  }`}
                >
                  {switching === acc.email ? '...' : shortLabel}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* User profile & allowed scopes */}
      <div className="border-t border-[#E2E8F0] p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="truncate text-xs font-semibold text-[#0F172A]">{user.full_name}</div>
            <div className="truncate text-[11px] text-[#64748B]">{user.email}</div>
          </div>
          <button
            type="button"
            onClick={logout}
            title="Sign out"
            className="rounded-md p-1.5 text-[#64748B] transition hover:bg-slate-100 hover:text-[#0F172A]"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="mt-2.5 flex flex-wrap gap-1">
          {user.allowed_departments.map((dept) => (
            <DepartmentBadge key={dept} value={dept} />
          ))}
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-[#0F172A]">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-[#E2E8F0] md:fixed md:inset-y-0 md:block">
        {sidebarContent}
      </aside>

      {/* Mobile top bar */}
      <div className="fixed inset-x-0 top-0 z-30 flex h-14 items-center justify-between border-b border-[#E2E8F0] bg-[#FFFFFF] px-4 md:hidden">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-md p-1.5 text-[#64748B] hover:bg-slate-100"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-semibold text-[#0F172A]">VaultRAG</span>
        </div>
        <DepartmentBadge value={user.role} />
      </div>

      {/* Mobile slide-over */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div
            className="fixed inset-0 bg-slate-900/25"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-64 max-w-[80vw] border-r border-[#E2E8F0]">
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main content area */}
      <main className="flex-1 pt-14 md:pl-64 md:pt-0">
        <div className="mx-auto max-w-6xl px-4 py-6 sm:px-8 sm:py-8">{children}</div>
      </main>
    </div>
  );
};
