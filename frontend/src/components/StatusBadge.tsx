interface StatusBadgeProps {
  label: string
  status: string
}

const STATUS_STYLES: Record<string, { pill: string; dot: string }> = {
  cloned: {
    pill: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25',
    dot: 'bg-emerald-400',
  },
  completed: {
    pill: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25',
    dot: 'bg-emerald-400',
  },
  approved: {
    pill: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25',
    dot: 'bg-emerald-400',
  },
  passed: {
    pill: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25',
    dot: 'bg-emerald-400',
  },
  ready_for_evaluation: {
    pill: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25',
    dot: 'bg-emerald-400',
  },
  cloning: {
    pill: 'bg-sky-500/10 text-sky-300 border-sky-500/25',
    dot: 'bg-sky-400 animate-pulse',
  },
  analyzing: {
    pill: 'bg-sky-500/10 text-sky-300 border-sky-500/25',
    dot: 'bg-sky-400 animate-pulse',
  },
  running: {
    pill: 'bg-sky-500/10 text-sky-300 border-sky-500/25',
    dot: 'bg-sky-400 animate-pulse',
  },
  pending: {
    pill: 'bg-amber-500/10 text-amber-300 border-amber-500/25',
    dot: 'bg-amber-400',
  },
  pending_review: {
    pill: 'bg-amber-500/10 text-amber-300 border-amber-500/25',
    dot: 'bg-amber-400',
  },
  not_started: {
    pill: 'bg-zinc-800/70 text-zinc-300 border-zinc-700/70',
    dot: 'bg-zinc-500',
  },
  failed: {
    pill: 'bg-rose-500/10 text-rose-300 border-rose-500/25',
    dot: 'bg-rose-400',
  },
  invalid_patch: {
    pill: 'bg-rose-500/10 text-rose-300 border-rose-500/25',
    dot: 'bg-rose-400',
  },
  timeout: {
    pill: 'bg-rose-500/10 text-rose-300 border-rose-500/25',
    dot: 'bg-rose-400',
  },
  rejected: {
    pill: 'bg-rose-500/10 text-rose-300 border-rose-500/25',
    dot: 'bg-rose-400',
  },
}

const DEFAULT_STYLE = {
  pill: 'bg-zinc-800/70 text-zinc-300 border-zinc-700/70',
  dot: 'bg-zinc-400',
}

export function StatusBadge({ label, status }: StatusBadgeProps) {
  const style = STATUS_STYLES[status] || DEFAULT_STYLE

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${style.pill}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      <span className="text-zinc-400">{label}:</span>
      <span className="capitalize">{status.replace(/_/g, ' ')}</span>
    </span>
  )
}
