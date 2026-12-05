import { useEffect, useState } from 'react'
import {
  executeAgentRunInDocker,
  fetchExecutionReport,
} from '../api/executions'
import { ApiError } from '../api/repositories'
import type { ExecutionReport } from '../types/executionReport'
import { StatusBadge } from './StatusBadge'
import { TestResultsBar } from './ui/Charts'

interface ExecutionReportPanelProps {
  agentRunId: number
  disabled: boolean
}

export function ExecutionReportPanel({
  agentRunId,
  disabled,
}: ExecutionReportPanelProps) {
  const [report, setReport] = useState<ExecutionReport | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isExecuting, setIsExecuting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchExecutionReport(agentRunId)
        if (!cancelled) {
          setReport(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load execution report.',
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

  async function handleExecute() {
    setIsExecuting(true)
    setError(null)
    try {
      const created = await executeAgentRunInDocker(agentRunId)
      setReport(created)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Docker execution failed.',
      )
    } finally {
      setIsExecuting(false)
    }
  }

  return (
    <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-slate-200">
          Docker Sandbox Execution
        </span>
        <button
          type="button"
          onClick={() => void handleExecute()}
          disabled={disabled || isExecuting}
          className="rounded bg-indigo-600 px-3 py-1 font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-40"
        >
          {isExecuting
            ? 'Running in Docker...'
            : report
              ? 'Re-run in Docker'
              : 'Execute in Docker'}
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
        <p className="text-slate-400">Checking execution report...</p>
      ) : !report ? (
        <p className="text-slate-400">
          Not executed in Docker yet.
        </p>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge label="Result" status={report.status} />
            <span className="font-mono text-slate-400">
              Image: {report.docker_image}
            </span>
            <span className="font-mono text-slate-400">
              Duration: {report.duration_ms} ms
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Original</div>
              <div
                className={
                  report.original_tests_passed
                    ? 'font-semibold text-emerald-300'
                    : 'font-semibold text-rose-300'
                }
              >
                {report.original_tests_passed ? 'Passed' : 'Failed'}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Functional</div>
              <div
                className={
                  report.functional_tests_passed
                    ? 'font-semibold text-emerald-300'
                    : 'font-semibold text-rose-300'
                }
              >
                {report.functional_tests_passed ? 'Passed' : 'Failed'}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Regression</div>
              <div
                className={
                  report.regression_tests_passed
                    ? 'font-semibold text-emerald-300'
                    : 'font-semibold text-rose-300'
                }
              >
                {report.regression_tests_passed ? 'Passed' : 'Failed'}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Passed</div>
              <div className="font-mono text-emerald-300">
                {report.passed_count}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Failed</div>
              <div className="font-mono text-rose-300">
                {report.failed_count}
              </div>
            </div>
            <div className="rounded border border-slate-800 bg-slate-900 p-2">
              <div className="text-slate-400">Errors</div>
              <div className="font-mono text-amber-300">
                {report.error_count}
              </div>
            </div>
          </div>

          <TestResultsBar
            passed={report.passed_count}
            failed={report.failed_count}
            errors={report.error_count}
          />

          {report.error_message && (
            <div className="rounded border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-rose-300">
              {report.error_message}
            </div>
          )}

          {(report.stdout || report.stderr) && (
            <details className="rounded border border-slate-800 bg-slate-900 p-2">
              <summary className="cursor-pointer font-medium text-slate-200">
                Container Execution Logs
              </summary>
              {report.stdout && (
                <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate-950 p-2 font-mono text-[11px] text-slate-200">
                  {report.stdout}
                </pre>
              )}
              {report.stderr && (
                <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate-950 p-2 font-mono text-[11px] text-rose-300">
                  {report.stderr}
                </pre>
              )}
            </details>
          )}
        </div>
      )}
    </div>
  )
}
