interface StatusBadgeProps {
  label: string
  status: string
}

const STATUS_STYLES: Record<string, string> = {
  cloned: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  approved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  passed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  ready_for_evaluation: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  cloning: 'bg-sky-500/15 text-sky-300 border-sky-500/30 animate-pulse',
  analyzing: 'bg-sky-500/15 text-sky-300 border-sky-500/30 animate-pulse',
  running: 'bg-sky-500/15 text-sky-300 border-sky-500/30 animate-pulse',
  pending: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  pending_review: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  not_started: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  invalid_patch: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  timeout: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  rejected: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
}

export function StatusBadge({ label, status }: StatusBadgeProps) {
  const style =
    STATUS_STYLES[status] || 'bg-slate-700/40 text-slate-300 border-slate-600/40'

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${style}`}
    >
      <span className="text-slate-400">{label}:</span>
      <span className="capitalize">{status.replace(/_/g, ' ')}</span>
    </span>
  )
}
