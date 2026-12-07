import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  Clock,
  Cpu,
  DollarSign,
  Hash,
  Search,
  ShieldAlert,
} from 'lucide-react';
import { ApiError, api } from '../api/client';
import { CitationDrawer } from '../components/CitationDrawer';
import { DepartmentBadge } from '../components/DepartmentBadge';
import { MarkdownAnswer } from '../components/MarkdownAnswer';
import { useAuth } from '../context/AuthContext';
import type { Citation, QueryResult } from '../types';

interface StarterPrompt {
  label: string;
  query: string;
  tag?: string;
}

function getStarterPrompts(role: string): StarterPrompt[] {
  if (role === 'finance') {
    return [
      {
        label: 'Gross margin floor & discount approval thresholds',
        query: 'What is our gross margin floor and when is CFO sign-off required for discounts?',
      },
      {
        label: 'Standard payment terms & quarterly billing uplift',
        query: 'What are the standard invoicing payment terms and quarterly billing uplift?',
      },
      {
        label: 'Test RBAC boundary (Engineering runbook)',
        query: 'What is the patronictl command for PostgreSQL primary failover?',
        tag: 'Tests RBAC refusal',
      },
    ];
  }
  if (role === 'sales') {
    return [
      {
        label: '30-day POC entry criteria',
        query: 'What are the entry criteria for a 30-day technical Proof of Concept (POC)?',
      },
      {
        label: 'Security questionnaire & MSA redline SLAs',
        query: 'What are the turnaround SLAs for InfoSec questionnaires and MSA legal redlines?',
      },
      {
        label: 'Test RBAC boundary (Finance margins)',
        query: 'What is the CFO blended gross margin floor and maximum discount approval matrix?',
        tag: 'Tests RBAC refusal',
      },
    ];
  }
  if (role === 'engineering') {
    return [
      {
        label: 'SEV-1 incident SLA & Kubernetes rollback procedure',
        query: 'What is the SEV-1 acknowledgment SLA and how do we roll back a Kubernetes deployment?',
      },
      {
        label: 'Supplier SCAR 8D closure timeline & AQL standard',
        query: 'What is the SCAR closure timeline and AQL inspection standard for incoming parts?',
      },
      {
        label: 'Test RBAC boundary (Finance pricing)',
        query: 'What is the Enterprise Multi-Site ARR list pricing and hardware gross margin floor?',
        tag: 'Tests RBAC refusal',
      },
    ];
  }
  // Admin
  return [
    {
      label: 'Finance: Discount approval tiers & gross margin floor',
      query: 'What is the gross margin floor and discount approval matrix for enterprise deals?',
    },
    {
      label: 'Engineering: PostgreSQL primary failover steps',
      query: 'How do we execute a PostgreSQL primary failover using Patroni?',
    },
    {
      label: 'Sales: MEDDPICC qualification & POC entry criteria',
      query: 'What are the MEDDPICC qualification requirements and POC entry criteria?',
    },
    {
      label: 'Public: NDA survival period & security incident reporting',
      query: 'How long do Mutual NDA confidentiality obligations survive and how fast must security incidents be reported?',
    },
  ];
}

export const WorkspacePage: React.FC = () => {
  const { user } = useAuth();
  const [queryText, setQueryText] = useState('');
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<QueryResult[]>([]);
  const [budgetError, setBudgetError] = useState<string | null>(null);
  const [generalError, setGeneralError] = useState<string | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);

  // Clear visible query history when switching users/roles so RBAC demos start fresh
  useEffect(() => {
    setHistory([]);
    setBudgetError(null);
    setGeneralError(null);
    setSelectedCitation(null);
    setQueryText('');
  }, [user?.email]);

  if (!user) return null;

  const runQuery = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    setLoading(true);
    setBudgetError(null);
    setGeneralError(null);
    try {
      const res = await api.ask(trimmed, 5);
      setHistory((prev) => [res, ...prev]);
      setQueryText('');
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setBudgetError(err.detail);
      } else {
        setGeneralError(
          err instanceof ApiError ? err.detail : 'Failed to execute knowledge query.'
        );
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void runQuery(queryText);
  };

  const starters = getStarterPrompts(user.role);

  return (
    <div className="mx-auto max-w-4xl">
      {/* Header */}
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#0F172A]">
            Knowledge Base Q&amp;A
          </h1>
          <p className="mt-1 text-sm text-[#64748B]">
            Grounded answers with verbatim citations from authorized company documentation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-[#64748B] mr-1">Authorized scope:</span>
          {user.allowed_departments.map((dept) => (
            <DepartmentBadge key={dept} value={dept} size="sm" />
          ))}
        </div>
      </div>

      {/* Query input */}
      <form
        onSubmit={handleSubmit}
        className="mb-6 rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] p-2 shadow-sm focus-within:border-[#2563EB] focus-within:ring-2 focus-within:ring-blue-500/15"
      >
        <div className="flex items-center gap-2">
          <Search className="ml-2.5 h-4 w-4 shrink-0 text-[#64748B]" />
          <input
            type="text"
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
            placeholder="Ask a question about policies, pricing, sales playbooks, or engineering runbooks..."
            className="w-full bg-transparent py-2 text-sm text-[#0F172A] placeholder:text-slate-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || queryText.trim().length < 2}
            className="shrink-0 rounded-lg bg-[#2563EB] px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? 'Searching...' : 'Ask'}
          </button>
        </div>
      </form>

      {/* Budget Exceeded Banner (HTTP 429) */}
      {budgetError && (
        <div className="mb-6 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
          <div>
            <div className="font-semibold">Monthly Usage Limit Reached (HTTP 429)</div>
            <p className="mt-0.5 text-xs text-red-800">{budgetError}</p>
          </div>
        </div>
      )}

      {generalError && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {generalError}
        </div>
      )}

      {/* Starter prompts when empty */}
      {history.length === 0 && !loading && (
        <div className="rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] p-6">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
              Suggested Questions for {user.role.charAt(0).toUpperCase() + user.role.slice(1)}
            </h2>
            <span className="text-xs text-[#64748B]">Hybrid pgvector + FTS (RRF)</span>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {starters.map((s, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => void runQuery(s.query)}
                className="group flex flex-col justify-between rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-left transition hover:border-blue-300 hover:bg-blue-50/30"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-xs font-semibold text-[#0F172A] group-hover:text-[#2563EB]">
                    {s.label}
                  </span>
                  <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-slate-400 group-hover:text-[#2563EB]" />
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-[#64748B]">{s.query}</p>
                {s.tag && (
                  <span className="mt-2 inline-flex w-fit items-center rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800 ring-1 ring-inset ring-amber-200">
                    {s.tag}
                  </span>
                )}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Results stream */}
      <div className="space-y-5">
        {history.map((item, idx) => (
          <article
            key={`${item.query}-${idx}`}
            className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-[#FFFFFF] shadow-sm"
          >
            {/* Question header */}
            <div className="border-b border-[#E2E8F0] bg-[#F8FAFC] px-6 py-3.5">
              <div className="text-sm font-semibold text-[#0F172A]">{item.query}</div>
            </div>

            {/* Answer body */}
            <div className="px-6 py-5">
              {item.status === 'refused_no_context' ? (
                <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50/70 p-4">
                  <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
                  <div>
                    <div className="text-sm font-semibold text-amber-950">
                      No authorized documentation found covering this topic
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-amber-900/80">
                      {item.answer} This request was recorded in the immutable audit log, and no
                      unverified answer was generated.
                    </p>
                  </div>
                </div>
              ) : (
                <>
                  <MarkdownAnswer
                    text={item.answer}
                    citations={item.citations}
                    onSelectCitation={setSelectedCitation}
                  />

                  {/* Clickable source chips */}
                  {item.citations.length > 0 && (
                    <div className="mt-5 border-t border-[#E2E8F0] pt-4">
                      <div className="mb-2.5 flex items-center gap-1.5 text-xs font-medium text-[#64748B]">
                        <BookOpen className="h-3.5 w-3.5" />
                        <span>Cited Sources (click to inspect excerpt)</span>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {item.citations.map((cit) => (
                          <button
                            key={cit.chunk_id}
                            type="button"
                            onClick={() => setSelectedCitation(cit)}
                            className="inline-flex items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1.5 text-xs transition hover:border-blue-300 hover:bg-blue-50/50"
                          >
                            <span className="font-mono font-semibold text-[#2563EB]">
                              [{cit.index}]
                            </span>
                            <span className="max-w-[200px] truncate font-medium text-[#0F172A]">
                              {cit.filename}
                            </span>
                            <span className="text-[#64748B]">{cit.section_label}</span>
                            <DepartmentBadge value={cit.department} />
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>

            {/* Compact telemetry footer */}
            <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 border-t border-[#E2E8F0] bg-[#F8FAFC] px-6 py-2.5 text-[11px] font-mono text-[#64748B]">
              <span className="inline-flex items-center gap-1">
                <Cpu className="h-3 w-3" />
                {item.provider} / {item.model_name}
              </span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {item.latency_ms} ms
              </span>
              <span className="inline-flex items-center gap-1">
                <Hash className="h-3 w-3" />
                {item.total_tokens.toLocaleString()} tokens
              </span>
              <span className="inline-flex items-center gap-1">
                <DollarSign className="h-3 w-3" />
                ${item.estimated_cost_usd.toFixed(5)}
              </span>
            </div>
          </article>
        ))}
      </div>

      {/* Slide-over Source Excerpt Drawer */}
      <CitationDrawer
        citation={selectedCitation}
        onClose={() => setSelectedCitation(null)}
      />
    </div>
  );
};
