import { useEffect, useState } from 'react'
import { ApiError } from '../api/repositories'
import { computeEvaluationScore, fetchEvaluationScore } from '../api/scores'
import type { EvaluationScore } from '../types/evaluationScore'

interface ScoreReportPanelProps {
  agentRunId: number
  disabled: boolean
}

export function ScoreReportPanel({
  agentRunId,
  disabled,
}: ScoreReportPanelProps) {
  const [score, setScore] = useState<EvaluationScore | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isComputing, setIsComputing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchEvaluationScore(agentRunId)
        if (!cancelled) {
          setScore(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load evaluation score.',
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

  async function handleCompute() {
    setIsComputing(true)
    setError(null)
    try {
      const created = await computeEvaluationScore(agentRunId)
      setScore(created)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to compute evaluation score.',
      )
    } finally {
      setIsComputing(false)
    }
  }

  const dimensions = score
    ? [
        {
          key: 'feature_correctness',
          label: 'Feature Correctness',
          val: score.feature_correctness_score,
          max: score.weights_used.feature_correctness ?? 30,
          explanation: score.explanations.feature_correctness,
        },
        {
          key: 'regression_safety',
          label: 'Regression Safety',
          val: score.regression_safety_score,
          max: score.weights_used.regression_safety ?? 25,
          explanation: score.explanations.regression_safety,
        },
        {
          key: 'security',
          label: 'Security',
          val: score.security_score,
          max: score.weights_used.security ?? 20,
          explanation: score.explanations.security,
        },
        {
          key: 'architecture_consistency',
          label: 'Architecture Consistency',
          val: score.architecture_consistency_score,
          max: score.weights_used.architecture_consistency ?? 15,
          explanation: score.explanations.architecture_consistency,
        },
        {
          key: 'code_change_efficiency',
          label: 'Code Change Efficiency',
          val: score.code_change_efficiency_score,
          max: score.weights_used.code_change_efficiency ?? 10,
          explanation: score.explanations.code_change_efficiency,
        },
      ]
    : []

  return (
    <div className="mt-3 rounded-lg border border-emerald-500/30 bg-slate-950/80 p-3 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-emerald-200">
          Objective Evaluation Score
        </span>
        <button
          type="button"
          onClick={() => void handleCompute()}
          disabled={disabled || isComputing}
          className="rounded bg-emerald-600 px-3 py-1 font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-40"
        >
          {isComputing
            ? 'Calculating...'
            : score
              ? 'Recalculate Score'
              : 'Calculate Score'}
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
        <p className="text-slate-400">Checking evaluation score...</p>
      ) : !score ? (
        <p className="text-slate-400">
          Run Docker Execution and Security Scan first, then click{' '}
          <strong>Calculate Score</strong>.
        </p>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-slate-800 bg-slate-900 p-3">
            <div>
              <div className="text-slate-400">Total Score</div>
              <div className="text-2xl font-bold text-white">
                {score.total_score}{' '}
                <span className="text-sm font-normal text-slate-400">/ 100</span>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {score.critical_security_failure && (
                <span className="rounded-full border border-rose-500/40 bg-rose-500/15 px-2.5 py-0.5 font-semibold text-rose-300">
                  Critical Security Failure
                </span>
              )}
              {score.critical_regression_failure && (
                <span className="rounded-full border border-rose-500/40 bg-rose-500/15 px-2.5 py-0.5 font-semibold text-rose-300">
                  Critical Regression Failure
                </span>
              )}
            </div>
          </div>

          <div className="space-y-2">
            {dimensions.map((d) => (
              <div
                key={d.key}
                className="rounded border border-slate-800 bg-slate-900 p-2.5 space-y-1"
              >
                <div className="flex items-center justify-between font-semibold">
                  <span className="text-slate-200">{d.label}</span>
                  <span className="font-mono text-indigo-300">
                    {d.val} / {d.max}
                  </span>
                </div>
                <p className="text-slate-400">{d.explanation}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
