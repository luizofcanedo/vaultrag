import React from 'react';
import type { Citation } from '../types';

interface MarkdownAnswerProps {
  text: string;
  citations: Citation[];
  onSelectCitation: (citation: Citation) => void;
}

/**
 * Renders clean structured prose/bullets with bold emphasis and interactive
 * clickable inline citation pills like [1], [2].
 */
export const MarkdownAnswer: React.FC<MarkdownAnswerProps> = ({
  text,
  citations,
  onSelectCitation,
}) => {
  const citationMap = new Map<number, Citation>();
  citations.forEach((c) => citationMap.set(c.index, c));

  const renderInline = (line: string, keyPrefix: string) => {
    // Split on inline citations [1] and bold **text**
    const parts = line.split(/(\[\d+\]|\*\*[^*]+\*\*)/g);
    return parts.map((part, idx) => {
      const citMatch = part.match(/^\[(\d+)\]$/);
      if (citMatch) {
        const num = Number(citMatch[1]);
        const target = citationMap.get(num);
        if (target) {
          return (
            <button
              key={`${keyPrefix}-${idx}`}
              type="button"
              onClick={() => onSelectCitation(target)}
              title={`${target.document_title} (${target.section_label})`}
              className="mx-0.5 inline-flex items-center rounded bg-blue-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#2563EB] ring-1 ring-inset ring-blue-200 transition hover:bg-blue-100"
            >
              [{num}]
            </button>
          );
        }
        return (
          <span
            key={`${keyPrefix}-${idx}`}
            className="mx-0.5 font-mono text-xs text-slate-500"
          >
            {part}
          </span>
        );
      }

      const boldMatch = part.match(/^\*\*(.+)\*\*$/);
      if (boldMatch) {
        return (
          <strong key={`${keyPrefix}-${idx}`} className="font-semibold text-[#0F172A]">
            {boldMatch[1]}
          </strong>
        );
      }

      return <React.Fragment key={`${keyPrefix}-${idx}`}>{part}</React.Fragment>;
    });
  };

  const lines = text.split('\n');
  const blocks: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];

  const flushBullets = (idx: number) => {
    if (bulletBuffer.length === 0) return;
    blocks.push(
      <ul key={`ul-${idx}`} className="my-2.5 space-y-2 pl-5 list-disc marker:text-slate-400">
        {bulletBuffer.map((b, bIdx) => (
          <li key={bIdx} className="text-[14.5px] leading-relaxed text-[#0F172A]">
            {renderInline(b, `li-${idx}-${bIdx}`)}
          </li>
        ))}
      </ul>
    );
    bulletBuffer = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushBullets(idx);
      return;
    }
    if (line.startsWith('- ') || line.startsWith('* ')) {
      bulletBuffer.push(line.slice(2).trim());
    } else {
      flushBullets(idx);
      blocks.push(
        <p key={`p-${idx}`} className="my-2 text-[14.5px] leading-relaxed text-[#0F172A]">
          {renderInline(line, `p-${idx}`)}
        </p>
      );
    }
  });
  flushBullets(lines.length);

  return <div className="space-y-1">{blocks}</div>;
};
