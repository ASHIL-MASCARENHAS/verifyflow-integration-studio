import React from "react";

interface BadgeProps {
  value: string | null | undefined;
  prefix?: string;
}

const STYLE_MAP: Record<string, string> = {
  approved: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  delivered: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  healthy: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  completed: "bg-slate-100 text-slate-700 ring-slate-500/20",
  low: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",

  manual_review: "bg-amber-50 text-amber-800 ring-amber-600/25",
  retrying: "bg-amber-50 text-amber-800 ring-amber-600/25",
  degraded: "bg-amber-50 text-amber-800 ring-amber-600/25",
  processing: "bg-sky-50 text-sky-700 ring-sky-600/20",
  accepted: "bg-sky-50 text-sky-700 ring-sky-600/20",
  pending: "bg-sky-50 text-sky-700 ring-sky-600/20",
  medium: "bg-amber-50 text-amber-800 ring-amber-600/25",

  rejected: "bg-rose-50 text-rose-700 ring-rose-600/20",
  dead_letter: "bg-rose-50 text-rose-700 ring-rose-600/20",
  action_required: "bg-rose-50 text-rose-700 ring-rose-600/20",
  failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
  high: "bg-rose-50 text-rose-700 ring-rose-600/20",
};

export const StatusBadge: React.FC<BadgeProps> = ({ value, prefix }) => {
  if (!value) {
    return (
      <span className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-500 ring-1 ring-inset ring-slate-300/60">
        pending
      </span>
    );
  }
  const style =
    STYLE_MAP[value] || "bg-slate-100 text-slate-700 ring-slate-500/20";
  const label = value.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${style}`}
    >
      {prefix ? <span className="opacity-70">{prefix}:</span> : null}
      {label}
    </span>
  );
};
