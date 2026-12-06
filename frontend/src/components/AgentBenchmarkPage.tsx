import { type FormEvent, useEffect, useState } from 'react'
import {
  executeAgentRun,
  fetchAgentProviders,
  fetchTaskAgentRuns,
} from '../api/agentEvaluations'
import { ApiError } from '../api/repositories'
import type {
  AgentEvaluationRun,
  AgentProviderInfo,
} from '../types/agentEvaluation'
import type { FeatureTask } from '../types/task'
import { ExecutionReportPanel } from './ExecutionReportPanel'
import { ScoreReportPanel } from './ScoreReportPanel'
import { SecurityReportPanel } from './SecurityReportPanel'
import { StatusBadge } from './StatusBadge'

interface AgentBenchmarkPageProps {
  task: FeatureTask
  onBack: () => void
}

export function AgentBenchmarkPage({ task, onBack }: AgentBenchmarkPageProps) {
  const [providers, setProviders] = useState<AgentProviderInfo[]>([])
  const [runs, setRuns] = useState<AgentEvaluationRun[]>([])
  const [provider, setProvider] = useState('gemini')
  const [modelName, setModelName] = useState('')
  const [temperature, setTemperature] = useState(0.2)
  const [timeoutSeconds, setTimeoutSeconds] = useState(120)
  const [isLoading, setIsLoading] = useState(true)
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const [providerList, runList] = await Promise.all([
          fetchAgentProviders(),
          fetchTaskAgentRuns(task.id),
        ])
        if (!cancelled) {
          setProviders(providerList)
          if (providerList.length > 0) {
            setProvider(providerList[0].provider)
            setModelName(providerList[0].default_model)
          }
          setRuns(runList)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load benchmark agent configuration.',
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
  }, [task.id])

  async function handleExecute(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsRunning(true)
    setError(null)
    try {
      const created = await executeAgentRun(task.id, {
        provider,
        model_name: modelName.trim() || null,
        temperature,
        timeout_seconds: timeoutSeconds,
      })
      setRuns((prev) => [created, ...prev])
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to execute coding agent.',
      )
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="space-y-1">
          <button
            type="button"
            onClick={onBack}
            className="text-xs font-medium text-indigo-400 hover:underline"
          >
            &larr; Back to Feature Tasks
          </button>
          <h2 className="text-xl font-bold text-white">
            AI Coding Agent Benchmark &mdash; {task.task_id}
          </h2>
          <p className="text-xs text-slate-400">
            {task.title} &middot; Base Commit:{' '}
            <span className="font-mono">
              {task.starting_commit_hash.slice(0, 12)}
            </span>
          </p>
        </div>
      </div>

      <form
        onSubmit={handleExecute}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4"
      >
        <div>
          <h3 className="text-sm font-semibold text-white">
            Configure &amp; Execute Coding Agent
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Each agent runs in an isolated Git worktree at the exact starting
            commit with zero access to reference patches or hidden tests.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Provider
            </label>
            <select
              value={provider}
              onChange={(e) => {
                const next = e.target.value
                setProvider(next)
                const match = providers.find((p) => p.provider === next)
                if (match) setModelName(match.default_model)
              }}
              disabled={isRunning}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              {providers.map((p) => (
                <option key={p.provider} value={p.provider}>
                  {p.display_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Model</label>
            <input
              type="text"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              disabled={isRunning}
              placeholder="gemini-3.5-flash-lite"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Temperature
            </label>
            <input
              type="number"
              min="0"
              max="1"
              step="0.1"
              value={temperature}
              onChange={(e) => setTemperature(Number(e.target.value))}
              disabled={isRunning}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Timeout (s)
            </label>
            <input
              type="number"
              min="10"
              max="600"
              value={timeoutSeconds}
              onChange={(e) => setTimeoutSeconds(Number(e.target.value))}
              disabled={isRunning}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isRunning || task.status !== 'approved'}
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
          >
            {isRunning ? 'Executing Agent...' : 'Run Benchmark Agent'}
          </button>
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
        >
          {error}
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
          Loading agent evaluation runs...
        </div>
      ) : runs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-8 text-center text-sm text-slate-400">
          No coding agent runs recorded yet. Configure a provider above and
          click <strong>Run Benchmark Agent</strong>.
        </div>
      ) : (
        <div className="space-y-4">
          {runs.map((run) => (
            <article
              key={run.id}
              className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono font-semibold text-slate-200">
                    {run.provider} / {run.model_name}
                  </span>
                  <StatusBadge label="Status" status={run.status} />
                </div>

                <div className="flex flex-wrap gap-3 font-mono text-slate-400">
                  {run.execution_time_ms !== null && (
                    <span>Time: {run.execution_time_ms} ms</span>
                  )}
                  {run.total_tokens !== null && (
                    <span>Tokens: {run.total_tokens}</span>
                  )}
                </div>
              </div>

              {run.error_message && (
                <div className="rounded border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-rose-300">
                  {run.error_message}
                </div>
              )}

              {run.agent_summary && (
                <p className="text-sm text-slate-300">{run.agent_summary}</p>
              )}

              <div className="flex flex-wrap gap-4 font-mono text-slate-400">
                <span>Start: {run.starting_commit_hash.slice(0, 12)}</span>
                {run.agent_commit_hash && (
                  <span>Agent Commit: {run.agent_commit_hash.slice(0, 12)}</span>
                )}
              </div>

              {run.modified_files.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  <span className="text-slate-400">Modified files:</span>
                  {run.modified_files.map((f) => (
                    <code
                      key={f}
                      className="rounded border border-slate-800 bg-slate-950 px-2 py-0.5 text-indigo-300"
                    >
                      {f}
                    </code>
                  ))}
                </div>
              )}

              {run.agent_patch && (
                <details className="rounded border border-slate-800 bg-slate-950 p-2">
                  <summary className="cursor-pointer font-medium text-slate-200">
                    Inspect Agent Unified Patch
                  </summary>
                  <pre className="mt-2 max-h-64 overflow-auto font-mono text-[11px] text-slate-200">
                    {run.agent_patch}
                  </pre>
                </details>
              )}

              <ExecutionReportPanel
                agentRunId={run.id}
                disabled={run.status !== 'ready_for_evaluation'}
              />

              <SecurityReportPanel
                agentRunId={run.id}
                disabled={run.status !== 'ready_for_evaluation'}
              />

              <ScoreReportPanel
                agentRunId={run.id}
                disabled={run.status !== 'ready_for_evaluation'}
              />
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
