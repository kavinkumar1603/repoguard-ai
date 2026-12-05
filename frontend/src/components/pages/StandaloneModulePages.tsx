import { useEffect, useState } from 'react'
import { fetchTaskAgentRuns } from '../../api/agentEvaluations'
import { ApiError } from '../../api/repositories'
import type { AgentEvaluationRun } from '../../types/agentEvaluation'
import type { FeatureTask } from '../../types/task'
import { BenchmarkPackagePanel } from '../BenchmarkPackagePanel'
import { ExecutionReportPanel } from '../ExecutionReportPanel'
import { ReferenceImplementationPanel } from '../ReferenceImplementationPanel'
import { ScoreReportPanel } from '../ScoreReportPanel'
import { SecurityReportPanel } from '../SecurityReportPanel'
import { EmptyState, ErrorAlert, LoadingState } from '../ui/DataState'

function RunSelector({
  runs,
  selectedRunId,
  onSelect,
}: {
  runs: AgentEvaluationRun[]
  selectedRunId: number | null
  onSelect: (id: number) => void
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
      <span className="font-semibold text-slate-200">Select Agent Run:</span>
      <select
        value={selectedRunId ?? ''}
        onChange={(e) => onSelect(Number(e.target.value))}
        className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-slate-100"
      >
        {runs.map((r) => (
          <option key={r.id} value={r.id}>
            Run #{r.id} &mdash; {r.provider}/{r.model_name} ({r.status})
          </option>
        ))}
      </select>
    </div>
  )
}

export function ReferenceReviewPage({ task }: { task: FeatureTask | null }) {
  if (!task) {
    return (
      <EmptyState
        title="No Feature Task Selected"
        description="Select an approved task to generate, inspect, and approve its Reference Implementation."
      />
    )
  }

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h2 className="text-xl font-bold text-white">
          Reference Implementation Review &mdash; {task.task_id}
        </h2>
        <p className="text-xs text-slate-400">{task.title}</p>
      </div>
      {task.status !== 'approved' ? (
        <EmptyState
          title="Task Not Approved Yet"
          description="Approve this task in Task Details before generating a reference implementation."
        />
      ) : (
        <ReferenceImplementationPanel taskDbId={task.id} />
      )}
    </div>
  )
}

export function PackageExportPage({ task }: { task: FeatureTask | null }) {
  if (!task) {
    return (
      <EmptyState
        title="No Feature Task Selected"
        description="Select an approved task to export and validate its reproducible Benchmark Task Package."
      />
    )
  }

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h2 className="text-xl font-bold text-white">
          Benchmark Package Export &mdash; {task.task_id}
        </h2>
        <p className="text-xs text-slate-400">{task.title}</p>
      </div>
      <BenchmarkPackagePanel taskDbId={task.id} />
    </div>
  )
}

export function SecurityAnalysisPage({ task }: { task: FeatureTask | null }) {
  const [runs, setRuns] = useState<AgentEvaluationRun[]>([])
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!task) return
    const taskId = task.id
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchTaskAgentRuns(taskId)
        if (!cancelled) {
          setRuns(data)
          setSelectedRunId(data[0]?.id ?? null)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : 'Failed to load agent runs.',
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
        description="Select a task to inspect security and code-quality analysis for its agent runs."
      />
    )
  }
  if (isLoading) return <LoadingState message="Loading agent runs..." />
  if (error) return <ErrorAlert message={error} />
  if (runs.length === 0) {
    return (
      <EmptyState
        title="No Agent Runs Found"
        description="Execute at least one AI coding agent on this task before running security analysis."
      />
    )
  }

  const activeRun = runs.find((r) => r.id === selectedRunId) || runs[0]

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h2 className="text-xl font-bold text-white">
          Security &amp; Code Quality Analysis &mdash; {task.task_id}
        </h2>
        <p className="text-xs text-slate-400">{task.title}</p>
      </div>
      <RunSelector
        runs={runs}
        selectedRunId={activeRun.id}
        onSelect={setSelectedRunId}
      />
      <SecurityReportPanel
        agentRunId={activeRun.id}
        disabled={activeRun.status !== 'ready_for_evaluation'}
      />
    </div>
  )
}

export function EvaluationReportsPage({ task }: { task: FeatureTask | null }) {
  const [runs, setRuns] = useState<AgentEvaluationRun[]>([])
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!task) return
    const taskId = task.id
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchTaskAgentRuns(taskId)
        if (!cancelled) {
          setRuns(data)
          setSelectedRunId(data[0]?.id ?? null)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : 'Failed to load agent runs.',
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
        description="Select a task to view complete Docker execution, security, and scoring evaluation reports."
      />
    )
  }
  if (isLoading) return <LoadingState message="Loading evaluation reports..." />
  if (error) return <ErrorAlert message={error} />
  if (runs.length === 0) {
    return (
      <EmptyState
        title="No Agent Runs Found"
        description="Execute at least one AI coding agent on this task to generate evaluation reports."
      />
    )
  }

  const activeRun = runs.find((r) => r.id === selectedRunId) || runs[0]
  const disabled = activeRun.status !== 'ready_for_evaluation'

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h2 className="text-xl font-bold text-white">
          Evaluation Reports &mdash; {task.task_id}
        </h2>
        <p className="text-xs text-slate-400">{task.title}</p>
      </div>
      <RunSelector
        runs={runs}
        selectedRunId={activeRun.id}
        onSelect={setSelectedRunId}
      />
      <ExecutionReportPanel agentRunId={activeRun.id} disabled={disabled} />
      <SecurityReportPanel agentRunId={activeRun.id} disabled={disabled} />
      <ScoreReportPanel agentRunId={activeRun.id} disabled={disabled} />
    </div>
  )
}
