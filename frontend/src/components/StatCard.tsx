import React from 'react';
import type { LucideIcon } from 'lucide-react';

interface StatCardProps {
  label: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  accent?: 'teal' | 'zinc' | 'emerald' | 'amber' | 'blue' | 'sky';
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  subtitle,
  icon: Icon,
  accent = 'teal',
}) => {
  const accentMap: Record<NonNullable<StatCardProps['accent']>, string> = {
    teal: 'bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800',
    blue: 'bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/60 dark:text-teal-300 dark:border-teal-800',
    sky: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800',
    zinc: 'bg-zinc-100 text-zinc-700 border-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:border-zinc-700',
    emerald:
      'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800',
    amber:
      'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
  };

  return (
    <div className="rounded-lg bg-white dark:bg-[#121215] border border-zinc-200 dark:border-zinc-800 p-4 flex items-start justify-between gap-3">
      <div className="space-y-1 min-w-0">
        <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400 truncate">{label}</p>
        <p className="font-mono text-2xl font-semibold text-zinc-900 dark:text-zinc-100 tracking-tight tabular-nums">
          {value}
        </p>
        {subtitle && (
          <p className="text-[11px] text-zinc-500 dark:text-zinc-400 truncate">{subtitle}</p>
        )}
      </div>
      <div
        className={`w-9 h-9 rounded-md border flex items-center justify-center shrink-0 ${accentMap[accent]}`}
      >
        <Icon className="w-4 h-4" />
      </div>
    </div>
  );
};
