import React from 'react';

const STYLES: Record<string, string> = {
  public: 'bg-slate-100 text-slate-700 border-slate-200',
  finance: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  sales: 'bg-blue-50 text-blue-700 border-blue-200',
  engineering: 'bg-amber-50 text-amber-800 border-amber-200',
  admin: 'bg-slate-900 text-white border-slate-900',
};

const LABELS: Record<string, string> = {
  public: 'Public',
  finance: 'Finance',
  sales: 'Sales',
  engineering: 'Engineering',
  admin: 'Admin',
};

export const DepartmentBadge: React.FC<{ value: string; size?: 'xs' | 'sm' }> = ({
  value,
  size = 'xs',
}) => {
  const key = value.toLowerCase();
  const cls = STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200';
  const sizeCls = size === 'xs' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-0.5 text-xs';

  return (
    <span
      className={`inline-flex items-center rounded-md border font-medium leading-4 ${cls} ${sizeCls}`}
    >
      {LABELS[key] || value}
    </span>
  );
};
