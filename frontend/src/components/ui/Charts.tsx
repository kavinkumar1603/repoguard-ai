interface BarItem {
  label: string
  value: number
  max: number
  colorClass?: string
}

export function HorizontalBarChart({ items }: { items: BarItem[] }) {
  if (items.length === 0) return null

  return (
    <div className="space-y-2.5">
      {items.map((item) => {
        const pct = item.max > 0 ? Math.min(100, Math.round((item.value / item.max) * 100)) : 0
        return (
          <div key={item.label} className="space-y-1 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-300">{item.label}</span>
              <span className="font-mono text-slate-200">
                {item.value} / {item.max} ({pct}%)
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className={`h-full rounded-full transition-all ${item.colorClass || 'bg-indigo-500'}`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}

export function TestResultsBar({
  passed,
  failed,
  errors,
}: {
  passed: number
  failed: number
  errors: number
}) {
  const total = passed + failed + errors
  if (total === 0) {
    return (
      <div className="text-xs text-slate-400">
        No individual test counts reported.
      </div>
    )
  }

  const pPct = Math.round((passed / total) * 100)
  const fPct = Math.round((failed / total) * 100)
  const ePct = Math.max(0, 100 - pPct - fPct)

  return (
    <div className="space-y-1.5 text-xs">
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
        {pPct > 0 && (
          <div className="bg-emerald-500" style={{ width: `${pPct}%` }} />
        )}
        {fPct > 0 && (
          <div className="bg-rose-500" style={{ width: `${fPct}%` }} />
        )}
        {ePct > 0 && (
          <div className="bg-amber-500" style={{ width: `${ePct}%` }} />
        )}
      </div>
      <div className="flex gap-4 font-mono text-[11px]">
        <span className="text-emerald-300">Passed: {passed}</span>
        <span className="text-rose-300">Failed: {failed}</span>
        <span className="text-amber-300">Errors: {errors}</span>
      </div>
    </div>
  )
}

export function SecurityBreakdownBar({
  newlyIntroduced,
  preExisting,
  inconclusive,
}: {
  newlyIntroduced: number
  preExisting: number
  inconclusive: number
}) {
  const total = newlyIntroduced + preExisting + inconclusive
  if (total === 0) {
    return (
      <div className="text-xs text-emerald-300">
        0 static findings across all categories.
      </div>
    )
  }

  const newPct = Math.round((newlyIntroduced / total) * 100)
  const prePct = Math.round((preExisting / total) * 100)
  const incPct = Math.max(0, 100 - newPct - prePct)

  return (
    <div className="space-y-1.5 text-xs">
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
        {newPct > 0 && (
          <div className="bg-rose-500" style={{ width: `${newPct}%` }} />
        )}
        {prePct > 0 && (
          <div className="bg-slate-500" style={{ width: `${prePct}%` }} />
        )}
        {incPct > 0 && (
          <div className="bg-amber-500" style={{ width: `${incPct}%` }} />
        )}
      </div>
      <div className="flex gap-4 font-mono text-[11px]">
        <span className="text-rose-300">New: {newlyIntroduced}</span>
        <span className="text-slate-300">Pre-existing: {preExisting}</span>
        <span className="text-amber-300">Inconclusive: {inconclusive}</span>
      </div>
    </div>
  )
}
