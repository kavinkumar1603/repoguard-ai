import { useEffect, useState } from 'react'
import { fetchTaskAgentRuns } from '../../api/agentEvaluations'
import { ApiError } from '../../api/repositories'
import type { AgentEvaluationRun } from '../../types/agentEvaluation'
import type { EvaluationScore } from '../../types/evaluationScore'
import type { FeatureTask } from '../../types/task'
import { HorizontalBarChart } from '../ui/Charts'
import { EmptyState, ErrorAlert, LoadingState } from '../ui/DataState'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

interface AgentComparisonPageProps {
  task: FeatureTask | null
}

export function AgentComparisonPage({ task }: AgentComparisonPageProps) {
  const [runs, setRuns] = useState<AgentEvaluationRun[]>([])
  const [scores, setScores] = useState<EvaluationScore[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!task) return
    const taskId = task.id
    let cancelled = false

    async function load() {
      setIsLoading(true)
      try {
        const [runList, scoreResp] = await Promise.all([
          fetchTaskAgentRuns(taskId),
          fetch(`${API_BASE_URL}/api/tasks/${taskId}/scores`),
        ])
        if (!scoreResp.ok) {
          throw new ApiError('Failed to fetch task scores.', scoreResp.status)
        }
        const scoreList: EvaluationScore[] = await scoreResp.json()
        if (!cancelled) {
          setRuns(runList)
          setScores(scoreList)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load agent comparison data.',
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
  }, [task])

  if (!task) {
    return (
      <EmptyState
        title="No Feature Task Selected"
        description="Select a task first to compare evaluated AI coding agents side-by-side."
      />
    )
  }

  if (isLoading) {
    return <LoadingState message="Loading agent comparison leaderboard..." />
  }

  if (error) {
    return <ErrorAlert message={error} />
  }

  if (scores.length === 0) {
    return (
      <EmptyState
        title="No Scored Agent Runs Yet"
        description="Run coding agents, execute their implementations in Docker, run security scans, and calculate scores to populate the comparison chart."
      />
    )
  }

  const runById = new Map(runs.map((r) => [r.id, r]))

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h2 className="text-xl font-bold text-white">
          Agent Comparison &mdash; {task.task_id}
        </h2>
        <p className="text-xs text-slate-400">
          Objective 100-point benchmark comparison across evaluated coding agent
          runs.
        </p>
      </div>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
        <h3 className="text-sm font-semibold text-white">
          Total Benchmark Score Comparison
        </h3>
        <HorizontalBarChart
          items={scores.map((s) => {
            const run = runById.get(s.agent_run_id)
            const label = run
              ? `Run #${run.id} (${run.provider}/${run.model_name})`
              : `Run #${s.agent_run_id}`
            return {
              label,
              value: s.total_score,
              max: 100,
              colorClass:
                s.critical_security_failure || s.critical_regression_failure
                  ? 'bg-rose-500'
                  : 'bg-emerald-500',
            }
          })}
        />
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2 pr-4">Agent Run</th>
              <th className="py-2 pr-4">Correctness</th>
              <th className="py-2 pr-4">Regression</th>
              <th className="py-2 pr-4">Security</th>
              <th className="py-2 pr-4">Architecture</th>
              <th className="py-2 pr-4">Efficiency</th>
              <th className="py-2 pr-4">Total</th>
              <th className="py-2 pr-4">Time / Tokens</th>
              <th className="py-2">Flags</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70 text-slate-200 font-mono">
            {scores.map((s) => {
              const run = runById.get(s.agent_run_id)
              return (
                <tr key={s.id}>
                  <td className="py-2.5 pr-4 font-sans">
                    <div className="font-semibold text-white">
                      {run ? `${run.provider} / ${run.model_name}` : `Run #${s.agent_run_id}`}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Run #{s.agent_run_id}
                    </div>
                  </td>
                  <td className="py-2.5 pr-4">{s.feature_correctness_score}</td>
                  <td className="py-2.5 pr-4">{s.regression_safety_score}</td>
                  <td className="py-2.5 pr-4">{s.security_score}</td>
                  <td className="py-2.5 pr-4">{s.architecture_consistency_score}</td>
                  <td className="py-2.5 pr-4">{s.code_change_efficiency_score}</td>
                  <td className="py-2.5 pr-4 font-bold text-indigo-300">
                    {s.total_score}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-400">
                    {run?.execution_time_ms ?? '-'}ms / {run?.total_tokens ?? '-'}tok
                  </td>
                  <td className="py-2.5 font-sans">
                    {s.critical_security_failure || s.critical_regression_failure ? (
                      <span className="rounded bg-rose-500/15 px-2 py-0.5 text-[11px] text-rose-300">
                        {[
                          s.critical_security_failure ? 'Sec' : null,
                          s.critical_regression_failure ? 'Reg' : null,
                        ]
                          .filter(Boolean)
                          .join(' + ')}
                      </span>
                    ) : (
                      <span className="text-emerald-300">Clean</span>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </section>
    </div>
  )
}
