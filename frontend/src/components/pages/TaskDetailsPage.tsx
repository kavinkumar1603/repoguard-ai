import { useState } from 'react'
import { ApiError } from '../../api/repositories'
import { reviewFeatureTask } from '../../api/tasks'
import type { FeatureTask, TaskReviewStatus } from '../../types/task'
import type { PageId } from '../SidebarNav'
import { StatusBadge } from '../StatusBadge'
import { EmptyState, ErrorAlert } from '../ui/DataState'

interface TaskDetailsPageProps {
  task: FeatureTask | null
  onTaskUpdated: (task: FeatureTask) => void
  onNavigate: (page: PageId) => void
}

export function TaskDetailsPage({
  task,
  onTaskUpdated,
  onNavigate,
}: TaskDetailsPageProps) {
  const [isUpdating, setIsUpdating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (!task) {
    return (
      <EmptyState
        title="No Feature Task Selected"
        description="Select a task from Feature Task Generation to inspect its requirements, acceptance criteria, edge cases, and constraints."
      />
    )
  }

  async function handleReview(status: TaskReviewStatus) {
    if (!task) return
    setIsUpdating(true)
    setError(null)
    try {
      const updated = await reviewFeatureTask(task.id, status)
      onTaskUpdated(updated)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Failed to update task status.',
      )
    } finally {
      setIsUpdating(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                {task.task_id}
              </span>
              <span className="rounded-full border border-slate-700 px-2.5 py-0.5 text-xs capitalize text-slate-300">
                {task.estimated_complexity} complexity
              </span>
              <StatusBadge label="Status" status={task.status} />
            </div>
            <h2 className="text-xl font-bold text-white">{task.title}</h2>
            <p className="text-xs font-mono text-slate-400">
              Starting Commit: {task.starting_commit_hash}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={isUpdating || task.status === 'approved'}
              onClick={() => void handleReview('approved')}
              className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
            >
              Approve Task
            </button>
            <button
              type="button"
              disabled={isUpdating || task.status === 'rejected'}
              onClick={() => void handleReview('rejected')}
              className="rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/20 disabled:opacity-40"
            >
              Reject Task
            </button>
          </div>
        </div>

        {error && <ErrorAlert message={error} />}

        <p className="text-sm text-slate-300">{task.description}</p>

        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
          <strong className="text-slate-200">Expected Behavior: </strong>
          <span className="text-slate-300">{task.expected_behavior}</span>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-4 space-y-2">
            <h3 className="font-semibold text-slate-200">
              Functional Requirements
            </h3>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
              {task.functional_requirements.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-4 space-y-2">
            <h3 className="font-semibold text-slate-200">
              Acceptance Criteria
            </h3>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
              {task.acceptance_criteria.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-4 space-y-2">
            <h3 className="font-semibold text-slate-200">Edge Cases</h3>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
              {task.edge_cases.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-4 space-y-2">
            <h3 className="font-semibold text-slate-200">
              Technical Constraints
            </h3>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
              {task.technical_constraints.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-4 space-y-2">
            <h3 className="font-semibold text-slate-200">
              Relevant Files &amp; Modules
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {task.relevant_files.map((f, i) => (
                <code
                  key={i}
                  className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 text-indigo-300"
                >
                  {f}
                </code>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-4 space-y-2">
            <h3 className="font-semibold text-slate-200">
              Must Remain Unchanged
            </h3>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
              {task.unchanged_functionality.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-800 text-xs">
          <button
            type="button"
            onClick={() => onNavigate('reference-review')}
            className="rounded-md border border-slate-700 px-3 py-1.5 text-slate-200 hover:border-indigo-500"
          >
            Reference Implementation &rarr;
          </button>
          <button
            type="button"
            onClick={() => onNavigate('test-results')}
            className="rounded-md border border-slate-700 px-3 py-1.5 text-slate-200 hover:border-indigo-500"
          >
            Test Execution Results &rarr;
          </button>
          <button
            type="button"
            onClick={() => onNavigate('agent-config')}
            className="rounded-md border border-slate-700 px-3 py-1.5 text-slate-200 hover:border-indigo-500"
          >
            Run Benchmark Agents &rarr;
          </button>
          <button
            type="button"
            onClick={() => onNavigate('package-export')}
            className="rounded-md border border-slate-700 px-3 py-1.5 text-slate-200 hover:border-indigo-500"
          >
            Export Package &rarr;
          </button>
        </div>
      </div>
    </div>
  )
}
