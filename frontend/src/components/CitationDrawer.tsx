import React from 'react';
import { FileText, Lock, X } from 'lucide-react';
import type { Citation } from '../types';
import { DepartmentBadge } from './DepartmentBadge';

interface CitationDrawerProps {
  citation: Citation | null;
  onClose: () => void;
}

export const CitationDrawer: React.FC<CitationDrawerProps> = ({ citation, onClose }) => {
  if (!citation) return null;

  const pct = Math.round(citation.relevance_score * 100);

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true">
      {/* Subtle backdrop */}
      <div
        className="fixed inset-0 bg-slate-900/20 backdrop-blur-[1px]"
        onClick={onClose}
      />

      {/* Drawer panel */}
      <aside className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-[#E2E8F0] bg-[#FFFFFF] shadow-xl">
        <div className="flex items-start justify-between border-b border-[#E2E8F0] px-6 py-4">
          <div className="min-w-0 pr-3">
            <div className="flex items-center gap-2">
              <span className="inline-flex h-5 items-center rounded bg-blue-50 px-1.5 font-mono text-xs font-semibold text-[#2563EB] ring-1 ring-inset ring-blue-200">
                [{citation.index}]
              </span>
              <span className="text-xs font-medium uppercase tracking-wide text-[#64748B]">
                Source Excerpt
              </span>
            </div>
            <h2 className="mt-1.5 truncate text-base font-semibold text-[#0F172A]">
              {citation.document_title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close source drawer"
            className="rounded-md p-1.5 text-[#64748B] transition hover:bg-slate-100 hover:text-[#0F172A]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {/* Metadata block */}
          <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#64748B]">Department</span>
              <DepartmentBadge value={citation.department} size="sm" />
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#64748B]">File</span>
              <span className="inline-flex items-center gap-1.5 font-mono text-[#0F172A]">
                <FileText className="h-3.5 w-3.5 text-[#64748B]" />
                {citation.filename}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#64748B]">Location</span>
              <span className="font-medium text-[#0F172A]">
                {citation.section_label}
                {citation.page_number ? ` · Page ${citation.page_number}` : ''}
              </span>
            </div>
            <div className="pt-1 border-t border-[#E2E8F0]">
              <div className="flex items-center justify-between text-xs mb-1.5">
                <span className="text-[#64748B]">Hybrid Relevance Score</span>
                <span className="font-mono font-semibold text-[#0F172A]">{pct}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className="h-full rounded-full bg-[#2563EB]"
                  style={{ width: `${Math.min(100, Math.max(8, pct))}%` }}
                />
              </div>
              <div className="mt-2 flex items-center justify-between text-[11px] font-mono text-[#64748B]">
                <span>pgvector cos: {citation.vector_similarity.toFixed(3)}</span>
                <span>ts_rank: {citation.fts_rank.toFixed(3)}</span>
              </div>
            </div>
          </div>

          {/* Verbatim chunk excerpt */}
          <div>
            <div className="mb-2 text-xs font-medium uppercase tracking-wide text-[#64748B]">
              Matched Chunk Content
            </div>
            <div className="rounded-lg border border-blue-200/80 bg-blue-50/40 p-4 text-sm leading-relaxed text-[#0F172A] whitespace-pre-wrap">
              {citation.excerpt}
            </div>
          </div>
        </div>

        <div className="border-t border-[#E2E8F0] bg-[#F8FAFC] px-6 py-3.5">
          <div className="flex items-center gap-2 text-xs text-[#64748B]">
            <Lock className="h-3.5 w-3.5 shrink-0 text-[#64748B]" />
            <span>
              Excerpt view only. Raw source file download is disabled by enterprise RBAC policy.
            </span>
          </div>
        </div>
      </aside>
    </div>
  );
};
