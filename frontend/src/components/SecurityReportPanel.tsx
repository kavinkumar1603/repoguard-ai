import { useEffect, useState } from 'react'
import { ApiError } from '../api/repositories'
import { fetchSecurityReport, runSecurityScan } from '../api/security'
import type { SecurityQualityReport } from '../types/securityReport'
import { SecurityBreakdownBar } from './ui/Charts'

interface SecurityReportPanelProps {
  agentRunId: number
  disabled: boolean
}

const ATTRIBUTION_STYLES: Record<string, string> = {
  newly_introduced: 'border-rose-500/30 bg-rose-500/15 text-rose-300',
  pre_existing: 'border-slate-600/40 bg-slate-800 text-slate-300',
  inconclusive: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
}

export function SecurityReportPanel({
  agentRunId,
  disabled,
}: SecurityReportPanelProps) {
  const [report, setReport] = useState<SecurityQualityReport | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isScanning, setIsScanning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchSecurityReport(agentRunId)
        if (!cancelled) {
          setReport(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load security report.',
          )
        }
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [agentRunId])

  async function handleScan() {
    setIsScanning(true)
    setError(null)
    try {
      const created = await runSecurityScan(agentRunId)
      setReport(created)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Security scan failed.',
      )
    } finally {
      setIsScanning(false)
    }
  }

  return (
    <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-slate-200">
          Security &amp; Code Quality Analysis
        </span>
        <button
          type="button"
          onClick={() => void handleScan()}
          disabled={disabled || isScanning}
          className="rounded bg-amber-600 px-3 py-1 font-semibold text-white transition hover:bg-amber-500 disabled:opacity-40"
        >
          {isScanning
            ? 'Scanning...'
            : report
              ? 'Re-run Security Scan'
              : 'Run Security Scan'}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-rose-300"
        >
          {error}
        </div>
      )}

      {isLoading ? (
        <p className="text-slate-400">Checking security report...</p>
      ) : !report ? (
        <p className="text-slate-400">
          No security &amp; quality scan run yet.
        </p>
      ) : (
        <div className="space-y-2.5">
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Newly Introduced</div>
              <div className="font-mono text-sm font-semibold text-rose-300">
                {report.newly_introduced_count}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Pre-Existing</div>
              <div className="font-mono text-sm font-semibold text-slate-300">
                {report.pre_existing_count}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Inconclusive</div>
              <div className="font-mono text-sm font-semibold text-amber-300">
                {report.inconclusive_count}
              </div>
            </div>
          </div>

          <SecurityBreakdownBar
            newlyIntroduced={report.newly_introduced_count}
            preExisting={report.pre_existing_count}
            inconclusive={report.inconclusive_count}
          />

          <div className="text-slate-400">
            Tools: <span className="font-mono text-slate-200">{report.tools_used.join(', ')}</span>
          </div>

          {(report.added_dependencies.length > 0 ||
            report.removed_dependencies.length > 0) && (
            <div className="rounded border border-slate-800 bg-slate-900 p-2 space-y-1">
              {report.added_dependencies.length > 0 && (
                <div className="text-amber-300">
                  Added dependencies:{' '}
                  {report.added_dependencies
                    .map((d) => `${d.package}@${d.version}`)
                    .join(', ')}
                </div>
              )}
              {report.removed_dependencies.length > 0 && (
                <div className="text-slate-300">
                  Removed dependencies:{' '}
                  {report.removed_dependencies
                    .map((d) => `${d.package}@${d.version}`)
                    .join(', ')}
                </div>
              )}
            </div>
          )}

          {report.auth_changes.length > 0 && (
            <div className="rounded border border-amber-500/30 bg-amber-500/10 p-2 text-amber-200">
              Detected {report.auth_changes.length} authentication/authorization
              diff line(s).
            </div>
          )}

          {report.findings.length > 0 ? (
            <details className="rounded border border-slate-800 bg-slate-900 p-2">
              <summary className="cursor-pointer font-medium text-slate-200">
                View Findings ({report.findings.length})
              </summary>
              <div className="mt-2 max-h-60 overflow-auto space-y-2">
                {report.findings.map((f, idx) => (
                  <div
                    key={idx}
                    className="rounded border border-slate-800 bg-slate-950 p-2 space-y-1"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-indigo-300">
                        [{f.tool}] {f.rule_id} &mdash; {f.file}:{f.line}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] capitalize ${ATTRIBUTION_STYLES[f.attribution] || ''}`}
                      >
                        {f.attribution.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <p className="text-slate-300">{f.message}</p>
                  </div>
                ))}
              </div>
            </details>
          ) : (
            <p className="text-emerald-300">
              No static security or code-quality findings reported by the
              configured tools.
            </p>
          )}

          <p className="text-[11px] italic text-slate-400">
            {report.disclaimer}
          </p>
        </div>
      )}
    </div>
  )
}
