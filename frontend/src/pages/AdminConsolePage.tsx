import React, { useCallback, useEffect, useState } from 'react';
import {
  Check,
  Copy,
  KeyRound,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react';
import { ApiError, api } from '../api/client';
import { DepartmentBadge } from '../components/DepartmentBadge';
import type {
  AuditLogItem,
  BudgetLimit,
  Department,
  LLMConfig,
  MCPKey,
  MCPKeyCreated,
  Provider,
  UsageOverview,
} from '../types';

type AdminSubTab = 'overview' | 'models' | 'budgets' | 'audit' | 'mcp';

const ALL_DEPTS: Department[] = ['public', 'finance', 'sales', 'engineering'];

export const AdminConsolePage: React.FC = () => {
  const [subTab, setSubTab] = useState<AdminSubTab>('overview');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Overview state
  const [usage, setUsage] = useState<UsageOverview | null>(null);

  // LLM Config state
  const [llmCfg, setLlmCfg] = useState<LLMConfig | null>(null);
  const [selProvider, setSelProvider] = useState<Provider>('local-grounded');
  const [selModel, setSelModel] = useState('vaultrag-local-v1');
  const [selTemp, setSelTemp] = useState(0.1);
  const [selMaxTokens, setSelMaxTokens] = useState(1024);
  const [selThreshold, setSelThreshold] = useState(0.22);
  const [savingModel, setSavingModel] = useState(false);

  // Budgets state
  const [budgets, setBudgets] = useState<BudgetLimit[]>([]);
  const [budgetScopeType, setBudgetScopeType] = useState<'role' | 'user'>('role');
  const [budgetScopeValue, setBudgetScopeValue] = useState('sales');
  const [budgetTokenLimit, setBudgetTokenLimit] = useState(500000);
  const [budgetUsdLimit, setBudgetUsdLimit] = useState(25);

  // Audit log state
  const [auditItems, setAuditItems] = useState<AuditLogItem[]>([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditStatus, setAuditStatus] = useState('');
  const [auditRole, setAuditRole] = useState('');
  const [auditSource, setAuditSource] = useState('');
  const [auditQuery, setAuditQuery] = useState('');

  // MCP keys state
  const [mcpKeys, setMcpKeys] = useState<MCPKey[]>([]);
  const [newKeyName, setNewKeyName] = useState('');
  const [newKeyDepts, setNewKeyDepts] = useState<Department[]>(['public', 'sales']);
  const [createdKey, setCreatedKey] = useState<MCPKeyCreated | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [u, cfg, b, k] = await Promise.all([
        api.getUsageOverview(),
        api.getLLMConfig(),
        api.listBudgets(),
        api.listMCPKeys(),
      ]);
      setUsage(u);
      setLlmCfg(cfg);
      setSelProvider(cfg.provider);
      setSelModel(cfg.model_name);
      setSelTemp(cfg.temperature);
      setSelMaxTokens(cfg.max_tokens);
      setSelThreshold(cfg.relevance_threshold);
      setBudgets(b);
      setMcpKeys(k);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to load admin data.');
    }
  }, []);

  const loadAudit = useCallback(async () => {
    try {
      const page = await api.listAuditLogs({
        status: auditStatus || undefined,
        role: auditRole || undefined,
        source: auditSource || undefined,
        q: auditQuery || undefined,
        limit: 50,
      });
      setAuditItems(page.items);
      setAuditTotal(page.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to load audit log.');
    }
  }, [auditStatus, auditRole, auditSource, auditQuery]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    void loadAudit();
  }, [loadAudit]);

  const handleSaveModel = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingModel(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.updateLLMConfig({
        provider: selProvider,
        model_name: selModel,
        temperature: selTemp,
        max_tokens: selMaxTokens,
        relevance_threshold: selThreshold,
      });
      setLlmCfg(updated);
      setNotice(`Active model switched live to ${updated.provider} / ${updated.model_name}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to update LLM configuration.');
    } finally {
      setSavingModel(false);
    }
  };

  const handleSaveBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await api.upsertBudget({
        scope_type: budgetScopeType,
        scope_value: budgetScopeValue,
        monthly_token_limit: Number(budgetTokenLimit),
        monthly_usd_limit: Number(budgetUsdLimit),
      });
      const updated = await api.listBudgets();
      setBudgets(updated);
      setNotice(`Saved monthly budget cap for ${budgetScopeType}:${budgetScopeValue}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to save budget.');
    }
  };

  const handleCreateMCPKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyName.trim() || newKeyDepts.length === 0) return;
    setError(null);
    setNotice(null);
    try {
      const created = await api.createMCPKey(newKeyName.trim(), newKeyDepts);
      setCreatedKey(created);
      setNewKeyName('');
      setMcpKeys(await api.listMCPKeys());
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to create MCP key.');
    }
  };

  const handleRevokeMCPKey = async (id: string) => {
    try {
      await api.revokeMCPKey(id);
      setMcpKeys(await api.listMCPKeys());
      setNotice('MCP API key revoked.');
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to revoke key.');
    }
  };

  const toggleDept = (d: Department) => {
    setNewKeyDepts((prev) =>
      prev.includes(d) ? prev.filter((item) => item !== d) : [...prev, d]
    );
  };

  const tabs: { id: AdminSubTab; label: string }[] = [
    { id: 'overview', label: 'Usage Overview' },
    { id: 'models', label: 'Model Switch' },
    { id: 'budgets', label: 'Budgets & Limits' },
    { id: 'audit', label: 'Audit Log' },
    { id: 'mcp', label: 'MCP API Keys' },
  ];

  const maxRoleQueries = Math.max(
    1,
    ...(usage?.by_role.map((r) => r.queries) ?? [1])
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#0F172A]">
            Admin Console
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Governance, model routing, monthly spending caps, immutable audit trail, and MCP keys.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            void loadAll();
            void loadAudit();
          }}
          className="inline-flex items-center gap-1.5 self-start rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-medium text-[#0F172A] hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5 text-[#64748B]" />
          <span>Refresh</span>
        </button>
      </div>

      {/* Sub-navigation underline tabs */}
      <div className="border-b border-[#E2E8F0]">
        <nav className="-mb-px flex flex-wrap gap-6">
          {tabs.map((t) => {
            const active = subTab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => {
                  setSubTab(t.id);
                  setNotice(null);
                  setError(null);
                }}
                className={`border-b-2 pb-3 text-sm font-medium transition ${
                  active
                    ? 'border-[#2563EB] text-[#2563EB]'
                    : 'border-transparent text-[#64748B] hover:text-[#0F172A]'
                }`}
              >
                {t.label}
              </button>
            );
          })}
        </nav>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <ShieldCheck className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* 1. OVERVIEW */}
      {subTab === 'overview' && usage && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-[#E2E8F0] bg-white p-5">
              <div className="text-xs font-medium text-[#64748B]">Total Queries</div>
              <div className="mt-2 text-2xl font-semibold text-[#0F172A]">
                {usage.total_queries.toLocaleString()}
              </div>
              <div className="mt-1 text-xs text-[#64748B]">
                {usage.answered_queries} answered · {usage.refused_queries} refused ·{' '}
                {usage.blocked_queries} blocked
              </div>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-white p-5">
              <div className="text-xs font-medium text-[#64748B]">Total Tokens</div>
              <div className="mt-2 text-2xl font-semibold text-[#0F172A]">
                {usage.total_tokens.toLocaleString()}
              </div>
              <div className="mt-1 font-mono text-xs text-[#64748B]">
                Est. spend ${usage.estimated_cost_usd.toFixed(4)}
              </div>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-white p-5">
              <div className="text-xs font-medium text-[#64748B]">Guardrail Refusal Rate</div>
              <div className="mt-2 text-2xl font-semibold text-[#0F172A]">
                {usage.refusal_rate.toFixed(1)}%
              </div>
              <div className="mt-1 text-xs text-[#64748B]">
                Out-of-scope or unauthorized topics
              </div>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-white p-5">
              <div className="text-xs font-medium text-[#64748B]">Average Latency</div>
              <div className="mt-2 text-2xl font-semibold text-[#0F172A]">
                {Math.round(usage.avg_latency_ms)} ms
              </div>
              <div className="mt-1 text-xs text-[#64748B]">
                Hybrid pgvector + FTS + synthesis
              </div>
            </div>
          </div>

          {/* Usage by Role chart */}
          <div className="rounded-xl border border-[#E2E8F0] bg-white p-6">
            <h2 className="text-sm font-semibold text-[#0F172A]">Usage by Department / Role</h2>
            <p className="mt-0.5 text-xs text-[#64748B]">
              Query volume and token consumption recorded across web and MCP channels.
            </p>
            {usage.by_role.length === 0 ? (
              <div className="py-8 text-center text-sm text-[#64748B]">
                No queries recorded yet. Ask a question in the Knowledge Q&amp;A workspace to
                populate live metrics.
              </div>
            ) : (
              <div className="mt-5 space-y-4">
                {usage.by_role.map((row) => {
                  const widthPct = Math.max(6, Math.round((row.queries / maxRoleQueries) * 100));
                  return (
                    <div key={row.role} className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <div className="flex items-center gap-2">
                          <DepartmentBadge value={row.role} />
                          <span className="font-medium text-[#0F172A]">
                            {row.queries} {row.queries === 1 ? 'query' : 'queries'}
                          </span>
                        </div>
                        <span className="font-mono text-[#64748B]">
                          {row.total_tokens.toLocaleString()} tok · $
                          {row.estimated_cost_usd.toFixed(5)}
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-[#2563EB]"
                          style={{ width: `${widthPct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 2. MODEL SWITCH */}
      {subTab === 'models' && llmCfg && (
        <form
          onSubmit={handleSaveModel}
          className="max-w-2xl space-y-5 rounded-xl border border-[#E2E8F0] bg-white p-6"
        >
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-[#2563EB]" />
            <h2 className="text-sm font-semibold text-[#0F172A]">
              Live LLM Provider &amp; Model Configuration
            </h2>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {llmCfg.available_providers.map((opt) => {
              const selected = selProvider === opt.provider;
              return (
                <button
                  key={opt.provider}
                  type="button"
                  onClick={() => {
                    setSelProvider(opt.provider);
                    if (!opt.models.includes(selModel)) {
                      setSelModel(opt.models[0]);
                    }
                  }}
                  className={`rounded-lg border p-3.5 text-left transition ${
                    selected
                      ? 'border-[#2563EB] bg-blue-50/40 ring-1 ring-[#2563EB]'
                      : 'border-[#E2E8F0] bg-white hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#0F172A]">{opt.label}</span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                        opt.configured
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-slate-100 text-[#64748B]'
                      }`}
                    >
                      {opt.configured ? 'Ready' : 'Key not set'}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-[#64748B]">{opt.note}</p>
                </button>
              );
            })}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">Model</label>
              <select
                value={selModel}
                onChange={(e) => setSelModel(e.target.value)}
                className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
              >
                {(
                  llmCfg.available_providers.find((p) => p.provider === selProvider)?.models ?? [
                    selModel,
                  ]
                ).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                Max Output Tokens
              </label>
              <input
                type="number"
                min={128}
                max={4096}
                step={64}
                value={selMaxTokens}
                onChange={(e) => setSelMaxTokens(Number(e.target.value))}
                className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#0F172A] focus:border-[#2563EB] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                Temperature ({selTemp.toFixed(2)})
              </label>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={selTemp}
                onChange={(e) => setSelTemp(Number(e.target.value))}
                className="w-full accent-[#2563EB]"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                Refusal Relevance Threshold ({selThreshold.toFixed(2)})
              </label>
              <input
                type="range"
                min={0.1}
                max={0.8}
                step={0.02}
                value={selThreshold}
                onChange={(e) => setSelThreshold(Number(e.target.value))}
                className="w-full accent-[#2563EB]"
              />
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-[#E2E8F0] pt-4">
            <span className="text-xs text-[#64748B]">
              Persisted in PostgreSQL — takes effect immediately with zero restart.
            </span>
            <button
              type="submit"
              disabled={savingModel}
              className="rounded-lg bg-[#2563EB] px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {savingModel ? 'Saving...' : 'Apply Model Config'}
            </button>
          </div>
        </form>
      )}

      {/* 3. BUDGETS */}
      {subTab === 'budgets' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 overflow-hidden rounded-xl border border-[#E2E8F0] bg-white">
            <div className="border-b border-[#E2E8F0] px-5 py-3.5">
              <h2 className="text-sm font-semibold text-[#0F172A]">
                Active Monthly Spending &amp; Token Caps
              </h2>
            </div>
            <div className="divide-y divide-[#E2E8F0]">
              {budgets.map((b) => {
                const tokPct =
                  b.monthly_token_limit > 0
                    ? Math.min(100, Math.round((b.current_month_tokens / b.monthly_token_limit) * 100))
                    : 100;
                const usdPct =
                  b.monthly_usd_limit > 0
                    ? Math.min(100, Math.round((b.current_month_usd / b.monthly_usd_limit) * 100))
                    : 100;
                const exceeded =
                  b.current_month_tokens >= b.monthly_token_limit ||
                  b.current_month_usd >= b.monthly_usd_limit;
                return (
                  <div key={b.id} className="p-5 space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-[#64748B]">
                          {b.scope_type}
                        </span>
                        <span className="text-sm font-semibold text-[#0F172A]">
                          {b.scope_value}
                        </span>
                        {exceeded && (
                          <span className="rounded bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700">
                            Cap Reached (429)
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setBudgetScopeType(b.scope_type);
                          setBudgetScopeValue(b.scope_value);
                          setBudgetTokenLimit(b.monthly_token_limit);
                          setBudgetUsdLimit(b.monthly_usd_limit);
                        }}
                        className="text-xs font-medium text-[#2563EB] hover:underline"
                      >
                        Edit
                      </button>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2 text-xs">
                      <div>
                        <div className="mb-1 flex justify-between text-[#64748B]">
                          <span>Tokens</span>
                          <span className="font-mono text-[#0F172A]">
                            {b.current_month_tokens.toLocaleString()} /{' '}
                            {b.monthly_token_limit.toLocaleString()}
                          </span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full rounded-full ${
                              tokPct >= 95 ? 'bg-red-500' : 'bg-[#2563EB]'
                            }`}
                            style={{ width: `${tokPct}%` }}
                          />
                        </div>
                      </div>
                      <div>
                        <div className="mb-1 flex justify-between text-[#64748B]">
                          <span>USD Spend</span>
                          <span className="font-mono text-[#0F172A]">
                            ${b.current_month_usd.toFixed(4)} / ${b.monthly_usd_limit.toFixed(2)}
                          </span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full rounded-full ${
                              usdPct >= 95 ? 'bg-red-500' : 'bg-emerald-600'
                            }`}
                            style={{ width: `${usdPct}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Upsert form */}
          <form
            onSubmit={handleSaveBudget}
            className="h-fit space-y-4 rounded-xl border border-[#E2E8F0] bg-white p-5"
          >
            <h3 className="text-sm font-semibold text-[#0F172A]">Update or Add Cap</h3>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#0F172A]">Scope Type</label>
              <select
                value={budgetScopeType}
                onChange={(e) => setBudgetScopeType(e.target.value as 'role' | 'user')}
                className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm"
              >
                <option value="role">Role</option>
                <option value="user">User Email</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#0F172A]">
                {budgetScopeType === 'role' ? 'Role Name' : 'User Email'}
              </label>
              <input
                type="text"
                required
                value={budgetScopeValue}
                onChange={(e) => setBudgetScopeValue(e.target.value)}
                placeholder={budgetScopeType === 'role' ? 'sales' : 'sales@northstar.demo'}
                className="w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#0F172A]">
                Monthly Token Cap
              </label>
              <input
                type="number"
                min={0}
                required
                value={budgetTokenLimit}
                onChange={(e) => setBudgetTokenLimit(Number(e.target.value))}
                className="w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#0F172A]">
                Monthly USD Cap ($)
              </label>
              <input
                type="number"
                min={0}
                step="0.01"
                required
                value={budgetUsdLimit}
                onChange={(e) => setBudgetUsdLimit(Number(e.target.value))}
                className="w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-lg bg-[#2563EB] px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Save Budget Limit
            </button>
          </form>
        </div>
      )}

      {/* 4. AUDIT LOG */}
      {subTab === 'audit' && (
        <div className="space-y-4">
          {/* Filters */}
          <div className="flex flex-wrap items-center gap-2.5">
            <input
              type="text"
              value={auditQuery}
              onChange={(e) => setAuditQuery(e.target.value)}
              placeholder="Filter query or user email..."
              className="w-60 rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs focus:border-[#2563EB] focus:outline-none"
            />
            <select
              value={auditStatus}
              onChange={(e) => setAuditStatus(e.target.value)}
              className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs"
            >
              <option value="">All statuses</option>
              <option value="answered">Answered</option>
              <option value="refused_no_context">Refused (No Context)</option>
              <option value="blocked_budget">Blocked (Budget)</option>
            </select>
            <select
              value={auditRole}
              onChange={(e) => setAuditRole(e.target.value)}
              className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs"
            >
              <option value="">All roles</option>
              <option value="admin">Admin</option>
              <option value="finance">Finance</option>
              <option value="sales">Sales</option>
              <option value="engineering">Engineering</option>
            </select>
            <select
              value={auditSource}
              onChange={(e) => setAuditSource(e.target.value)}
              className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs"
            >
              <option value="">All sources</option>
              <option value="web">Web</option>
              <option value="mcp">MCP</option>
            </select>
            <span className="ml-auto text-xs text-[#64748B]">
              {auditTotal} immutable {auditTotal === 1 ? 'record' : 'records'}
            </span>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-white">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
                <thead className="bg-[#F8FAFC] uppercase tracking-wider text-[#64748B]">
                  <tr>
                    <th className="px-4 py-3">Timestamp</th>
                    <th className="px-4 py-3">User / Actor</th>
                    <th className="px-4 py-3">Query</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Cited Docs</th>
                    <th className="px-4 py-3">Model / Metrics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0]">
                  {auditItems.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-10 text-center text-[#64748B]">
                        No matching audit records found.
                      </td>
                    </tr>
                  ) : (
                    auditItems.map((log) => (
                      <tr key={log.id} className="hover:bg-slate-50/70">
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-[#64748B]">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-[#0F172A]">{log.user_email}</div>
                          <div className="mt-0.5 flex items-center gap-1">
                            <DepartmentBadge value={log.role} />
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-[#64748B]">
                              {log.source}
                            </span>
                          </div>
                        </td>
                        <td className="max-w-xs px-4 py-3 text-[#0F172A]">{log.query_text}</td>
                        <td className="whitespace-nowrap px-4 py-3">
                          <span
                            className={`inline-flex rounded-md px-2 py-0.5 font-medium ${
                              log.status === 'answered'
                                ? 'bg-emerald-50 text-emerald-700'
                                : log.status === 'refused_no_context'
                                ? 'bg-amber-50 text-amber-800'
                                : 'bg-red-50 text-red-700'
                            }`}
                          >
                            {log.status}
                          </span>
                        </td>
                        <td className="max-w-[180px] px-4 py-3 text-[#64748B]">
                          {log.cited_documents.length > 0
                            ? log.cited_documents.join(', ')
                            : '—'}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-[#64748B]">
                          <div>{log.model_name}</div>
                          <div>
                            {log.latency_ms}ms · {log.total_tokens} tok · $
                            {log.estimated_cost_usd.toFixed(5)}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* 5. MCP API KEYS */}
      {subTab === 'mcp' && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 space-y-4">
            {createdKey && (
              <div className="rounded-xl border border-blue-200 bg-blue-50/70 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#0F172A]">
                    New Scoped MCP API Key Created — Copy Once
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(createdKey.api_key);
                      setCopiedKey(true);
                      setTimeout(() => setCopiedKey(false), 2000);
                    }}
                    className="inline-flex items-center gap-1 rounded-md bg-white px-2.5 py-1 text-xs font-medium text-[#2563EB] ring-1 ring-blue-200 hover:bg-blue-50"
                  >
                    {copiedKey ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                    <span>{copiedKey ? 'Copied' : 'Copy Key'}</span>
                  </button>
                </div>
                <code className="mt-2 block break-all rounded-md bg-white px-3 py-2 font-mono text-xs text-[#0F172A] ring-1 ring-blue-100">
                  {createdKey.api_key}
                </code>
                <p className="mt-2 text-[11px] text-[#64748B]">
                  Stored hashed (SHA-256) on the server. Scope:{' '}
                  {createdKey.allowed_departments.join(', ')}.
                </p>
              </div>
            )}

            <div className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-white">
              <div className="border-b border-[#E2E8F0] px-5 py-3.5">
                <h2 className="text-sm font-semibold text-[#0F172A]">
                  Read-Only Scoped MCP API Keys
                </h2>
              </div>
              {mcpKeys.length === 0 ? (
                <div className="p-8 text-center text-sm text-[#64748B]">
                  No MCP keys created yet. Generate a department-scoped key to connect Claude
                  Desktop or Cursor.
                </div>
              ) : (
                <div className="divide-y divide-[#E2E8F0]">
                  {mcpKeys.map((k) => (
                    <div
                      key={k.id}
                      className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <KeyRound className="h-3.5 w-3.5 text-[#64748B]" />
                          <span className="text-sm font-medium text-[#0F172A]">{k.name}</span>
                          <span className="font-mono text-xs text-[#64748B]">
                            {k.key_prefix}…
                          </span>
                          {k.is_revoked && (
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-[#64748B]">
                              Revoked
                            </span>
                          )}
                        </div>
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                          {k.allowed_departments.map((d) => (
                            <DepartmentBadge key={d} value={d} />
                          ))}
                          <span className="ml-1 text-[11px] text-[#64748B]">
                            {k.last_used_at
                              ? `Last used ${new Date(k.last_used_at).toLocaleString()}`
                              : 'Never used'}
                          </span>
                        </div>
                      </div>
                      {!k.is_revoked && (
                        <button
                          type="button"
                          onClick={() => void handleRevokeMCPKey(k.id)}
                          className="rounded-md border border-red-200 px-2.5 py-1 text-xs font-medium text-red-600 hover:bg-red-50"
                        >
                          Revoke
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Create key form */}
          <form
            onSubmit={handleCreateMCPKey}
            className="h-fit space-y-4 rounded-xl border border-[#E2E8F0] bg-white p-5"
          >
            <h3 className="text-sm font-semibold text-[#0F172A]">Generate Scoped Key</h3>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#0F172A]">Key Label</label>
              <input
                type="text"
                required
                value={newKeyName}
                onChange={(e) => setNewKeyName(e.target.value)}
                placeholder="e.g. Sales Cursor Integration"
                className="w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#0F172A]">
                Permitted Departments
              </label>
              <div className="space-y-2">
                {ALL_DEPTS.map((d) => (
                  <label
                    key={d}
                    className="flex cursor-pointer items-center gap-2 text-xs text-[#0F172A]"
                  >
                    <input
                      type="checkbox"
                      checked={newKeyDepts.includes(d)}
                      onChange={() => toggleDept(d)}
                      className="rounded border-slate-300 text-[#2563EB] focus:ring-[#2563EB]"
                    />
                    <span className="capitalize">{d}</span>
                  </label>
                ))}
              </div>
            </div>
            <button
              type="submit"
              disabled={!newKeyName.trim() || newKeyDepts.length === 0}
              className="w-full rounded-lg bg-[#2563EB] px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              Generate Read-Only Key
            </button>
          </form>
        </div>
      )}
    </div>
  );
};
