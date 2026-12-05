export function LoadingState({ message = 'Loading...' }: { message?: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-10 text-center space-y-2">
      <div className="mx-auto h-5 w-5 animate-spin rounded-full border-2 border-indigo-400 border-t-transparent" />
      <p className="text-sm text-slate-400">{message}</p>
    </div>
  )
}

export function EmptyState({
  title,
  description,
}: {
  title: string
  description: string
}) {
  return (
    <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-10 text-center space-y-1.5">
      <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
      <p className="text-xs text-slate-400 max-w-md mx-auto">{description}</p>
    </div>
  )
}

export function ErrorAlert({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
    >
      {message}
    </div>
  )
}

export function MetricCard({
  label,
  value,
  sublabel,
}: {
  label: string
  value: string | number
  sublabel?: string
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <p className="text-xs text-slate-400">{label}</p>
      <p className="mt-1 text-2xl font-bold text-white">{value}</p>
      {sublabel && <p className="mt-0.5 text-[11px] text-slate-500">{sublabel}</p>}
    </div>
  )
}
