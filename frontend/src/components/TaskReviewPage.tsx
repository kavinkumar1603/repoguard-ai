import { type FormEvent, useEffect, useState } from 'react'
import { ApiError } from '../api/repositories'
import {
  fetchRepositoryTasks,
  generateRepositoryTasks,
  reviewFeatureTask,
} from '../api/tasks'
import type { Repository } from '../types/repository'
import type {
  AIUsageSummary,
  FeatureTask,
  TaskReviewStatus,
} from '../types/task'
import { BenchmarkPackagePanel } from './BenchmarkPackagePanel'
import { ReferenceImplementationPanel } from './ReferenceImplementationPanel'
import { StatusBadge } from './StatusBadge'

interface TaskReviewPageProps {
  repository: Repository
  onBack: () => void
  onSelectForDetails?: (task: FeatureTask) => void
  onSelectForTests: (task: FeatureTask) => void
  onSelectForAgents: (task: FeatureTask) => void
}

const COMPLEXITY_STYLES: Record<string, string> = {
  low: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  medium: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  high: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
}

export function TaskReviewPage({
  repository,
  onBack,
  onSelectForDetails,
  onSelectForTests,
  onSelectForAgents,
}: TaskReviewPageProps) {
  const [tasks, setTasks] = useState<FeatureTask[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isGenerating, setIsGenerating] = useState(false)
  const [updatingTaskId, setUpdatingTaskId] = useState<number | null>(null)
  const [maxTasks, setMaxTasks] = useState(3)
  const [focusArea, setFocusArea] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [lastUsage, setLastUsage] = useState<AIUsageSummary | null>(null)
  const [rejectedNotes, setRejectedNotes] = useState<string[]>([])

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchRepositoryTasks(repository.id)
        if (!cancelled) {
          setTasks(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load generated tasks.',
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
  }, [repository.id])

  async function handleGenerate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsGenerating(true)
    setError(null)
    setRejectedNotes([])
    try {
      const result = await generateRepositoryTasks(
        repository.id,
        maxTasks,
        focusArea,
      )
      setTasks((prev) => [...result.tasks, ...prev])
      setLastUsage(result.usage)
      setRejectedNotes(result.rejected_reasons)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to generate feature tasks.',
      )
    } finally {
      setIsGenerating(false)
    }
  }

  async function handleReview(taskDbId: number, status: TaskReviewStatus) {
    setUpdatingTaskId(taskDbId)
    setError(null)
    try {
      const updated = await reviewFeatureTask(taskDbId, status)
      setTasks((prev) =>
        prev.map((item) => (item.id === taskDbId ? updated : item)),
      )
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to update task status.',
      )
    } finally {
      setUpdatingTaskId(null)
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
            &larr; Back to Repositories
          </button>
          <h2 className="text-xl font-bold text-white">
            AI Feature Tasks &mdash; {repository.owner} / {repository.name}
          </h2>
          <p className="text-xs text-slate-400 font-mono">
            Commit: {repository.latest_commit_hash?.slice(0, 12) || 'N/A'}
          </p>
        </div>
      </div>

      <form
        onSubmit={handleGenerate}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4"
      >
        <div>
          <h3 className="text-sm font-semibold text-white">
            Generate Feature-Development Tasks (Google Gemini)
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Proposes realistic, testable tasks from the structured repository
            analysis and validates them against existing endpoints and files.
          </p>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            value={focusArea}
            onChange={(e) => setFocusArea(e.target.value)}
            placeholder="Optional focus area (e.g. validation, pagination, rate limiting)"
            disabled={isGenerating}
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <select
            value={maxTasks}
            onChange={(e) => setMaxTasks(Number(e.target.value))}
            disabled={isGenerating}
            aria-label="Number of tasks"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
          >
            {[1, 2, 3, 4, 5].map((n) => (
              <option key={n} value={n}>
                {n} {n === 1 ? 'task' : 'tasks'}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={isGenerating || repository.analysis_status !== 'completed'}
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGenerating ? 'Generating...' : 'Generate Tasks'}
          </button>
        </div>

        {repository.analysis_status !== 'completed' && (
          <p className="text-xs text-amber-300">
            Run Repository Intelligence analysis before generating tasks.
          </p>
        )}
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
        >
          {error}
        </div>
      )}

      {lastUsage && (
        <div className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-4 py-2.5 text-xs text-indigo-200 flex flex-wrap gap-4">
          <span>
            Model: <strong className="font-mono">{lastUsage.model_name}</strong>
          </span>
          {lastUsage.prompt_tokens !== null && (
            <span>Prompt tokens: {lastUsage.prompt_tokens}</span>
          )}
          {lastUsage.completion_tokens !== null && (
            <span>Completion tokens: {lastUsage.completion_tokens}</span>
          )}
          {lastUsage.total_tokens !== null && (
            <span>Total tokens: {lastUsage.total_tokens}</span>
          )}
        </div>
      )}

      {rejectedNotes.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200 space-y-1">
          <p className="font-semibold">
            Filtered {rejectedNotes.length} invalid/duplicate candidate(s):
          </p>
          <ul className="list-disc pl-4 space-y-0.5">
            {rejectedNotes.map((note, idx) => (
              <li key={idx}>{note}</li>
            ))}
          </ul>
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
          Loading generated tasks...
        </div>
      ) : tasks.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-8 text-center text-sm text-slate-400">
          No tasks generated yet. Click <strong>Generate Tasks</strong> above to
          create feature-development tasks.
        </div>
      ) : (
        <div className="space-y-5">
          {tasks.map((task) => (
            <article
              key={task.id}
              className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 shadow-md space-y-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                      {task.task_id}
                    </span>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${COMPLEXITY_STYLES[task.estimated_complexity] || ''}`}
                    >
                      {task.estimated_complexity} complexity
                    </span>
                    <StatusBadge label="Status" status={task.status} />
                  </div>
                  <h3 className="text-lg font-semibold text-white">
                    {task.title}
                  </h3>
                  <p className="text-xs font-mono text-slate-400">
                    Base Commit: {task.starting_commit_hash.slice(0, 12)}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {onSelectForDetails && (
                    <button
                      type="button"
                      onClick={() => onSelectForDetails(task)}
                      className="rounded-md border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-indigo-500"
                    >
                      Details
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={
                      updatingTaskId === task.id || task.status === 'approved'
                    }
                    onClick={() => void handleReview(task.id, 'approved')}
                    className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-40"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    disabled={
                      updatingTaskId === task.id || task.status === 'rejected'
                    }
                    onClick={() => void handleReview(task.id, 'rejected')}
                    className="rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-300 transition hover:bg-rose-500/20 disabled:opacity-40"
                  >
                    Reject
                  </button>
                </div>
              </div>

              <p className="text-sm text-slate-300">{task.description}</p>

              <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs">
                <span className="font-semibold text-slate-200">
                  Expected Behavior:{' '}
                </span>
                <span className="text-slate-300">{task.expected_behavior}</span>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
                <div className="space-y-1.5">
                  <h4 className="font-semibold text-slate-200">
                    Functional Requirements
                  </h4>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {task.functional_requirements.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-1.5">
                  <h4 className="font-semibold text-slate-200">
                    Acceptance Criteria
                  </h4>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {task.acceptance_criteria.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-1.5">
                  <h4 className="font-semibold text-slate-200">Edge Cases</h4>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {task.edge_cases.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-1.5">
                  <h4 className="font-semibold text-slate-200">
                    Technical Constraints
                  </h4>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {task.technical_constraints.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-1.5">
                  <h4 className="font-semibold text-slate-200">
                    Relevant Files &amp; Modules
                  </h4>
                  <div className="flex flex-wrap gap-1.5">
                    {task.relevant_files.map((file, i) => (
                      <code
                        key={i}
                        className="rounded border border-slate-800 bg-slate-950 px-2 py-0.5 text-indigo-300"
                      >
                        {file}
                      </code>
                    ))}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <h4 className="font-semibold text-slate-200">
                    Must Remain Unchanged
                  </h4>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {task.unchanged_functionality.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {task.status === 'approved' && (
                <>
                  <div className="pt-2 flex flex-wrap justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => onSelectForTests(task)}
                      className="rounded-md border border-indigo-500/40 bg-indigo-500/10 px-3 py-1.5 text-xs font-semibold text-indigo-300 transition hover:bg-indigo-500/20"
                    >
                      Open Automated Test Suite &rarr;
                    </button>
                    <button
                      type="button"
                      onClick={() => onSelectForAgents(task)}
                      className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-300 transition hover:bg-emerald-500/20"
                    >
                      Run Benchmark Agents &rarr;
                    </button>
                  </div>
                  <ReferenceImplementationPanel taskDbId={task.id} />
                  <BenchmarkPackagePanel taskDbId={task.id} />
                </>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
