import { useEffect, useState } from 'react'
import { type DashboardOverview, fetchDashboardOverview } from '../../api/dashboard'
import { ApiError } from '../../api/repositories'
import type { PageId } from '../SidebarNav'
import { ErrorAlert, LoadingState, MetricCard } from '../ui/DataState'

interface OverviewDashboardPageProps {
  onNavigate: (page: PageId) => void
}

export function OverviewDashboardPage({
  onNavigate,
}: OverviewDashboardPageProps) {
  const [overview, setOverview] = useState<DashboardOverview | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchDashboardOverview()
        if (!cancelled) {
          setOverview(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load dashboard overview.',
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
  }, [])

  if (isLoading) {
    return <LoadingState message="Loading RepoGuard AI platform metrics..." />
  }

  if (error) {
    return <ErrorAlert message={error} />
  }

  if (!overview) {
    return null
  }

  const c = overview.counts

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
        <h2 className="text-xl font-bold text-white">
          RepoGuard AI &mdash; Benchmark Overview
        </h2>
        <p className="mt-1 text-sm text-slate-400">
          Live pipeline telemetry from PostgreSQL across repository ingestion,
          AST intelligence, task generation, isolated Docker execution, security
          attribution, and deterministic scoring.
        </p>
      </div>

      <section className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
        <MetricCard
          label="Repositories"
          value={c.repositories_total}
          sublabel={`${c.repositories_cloned} cloned`}
        />
        <MetricCard
          label="Completed Analyses"
          value={c.analyses_completed}
          sublabel="Tree-sitter + manifest"
        />
        <MetricCard
          label="Feature Tasks"
          value={c.tasks_total}
          sublabel={`${c.tasks_approved} approved`}
        />
        <MetricCard
          label="Approved References"
          value={c.references_approved}
          sublabel="Validated in worktrees"
        />
        <MetricCard
          label="Approved Test Suites"
          value={c.test_suites_approved}
          sublabel="Mutation-verified"
        />
        <MetricCard
          label="Agent Runs"
          value={c.agent_runs_total}
          sublabel={`${c.executions_total} Docker executions`}
        />
        <MetricCard
          label="Average Score"
          value={overview.average_score !== null ? `${overview.average_score}/100` : 'N/A'}
          sublabel={`${c.scores_total} scored runs`}
        />
        <MetricCard
          label="Benchmark Packages"
          value={c.packages_total}
          sublabel="Reproducible ZIPs"
        />
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white">
            Quick Workflow Navigation
          </h3>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {[
              { id: 'repositories' as PageId, label: 'Connect Repository' },
              { id: 'analysis' as PageId, label: 'Inspect Architecture' },
              { id: 'task-generation' as PageId, label: 'Generate AI Tasks' },
              { id: 'agent-config' as PageId, label: 'Run Benchmark Agent' },
              { id: 'agent-comparison' as PageId, label: 'Compare Agents' },
              { id: 'package-export' as PageId, label: 'Export Task Package' },
            ].map((btn) => (
              <button
                key={btn.id}
                type="button"
                onClick={() => onNavigate(btn.id)}
                className="rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-2 text-left font-medium text-slate-200 transition hover:border-indigo-500/50 hover:text-indigo-300"
              >
                {btn.label} &rarr;
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white">
            Recent Evaluation Scores
          </h3>
          {overview.recent_scores.length === 0 ? (
            <p className="text-xs text-slate-400">
              No evaluation scores recorded yet. Run an agent, execute its tests
              in Docker, run security analysis, and calculate a score.
            </p>
          ) : (
            <div className="space-y-2 text-xs">
              {overview.recent_scores.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2"
                >
                  <span className="font-mono text-slate-300">
                    Run #{s.agent_run_id} (Task #{s.task_id})
                  </span>
                  <div className="flex items-center gap-2">
                    {(s.critical_security_failure ||
                      s.critical_regression_failure) && (
                      <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-300">
                        Critical Flag
                      </span>
                    )}
                    <span className="font-mono font-semibold text-indigo-300">
                      {s.total_score} / 100
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
