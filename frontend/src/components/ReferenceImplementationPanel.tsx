import { useEffect, useState } from 'react'
import {
  fetchReferenceImplementation,
  generateReferenceImplementation,
  reviewReferenceImplementation,
} from '../api/referenceImplementations'
import { ApiError } from '../api/repositories'
import type { ReferenceImplementation } from '../types/referenceImplementation'
import { StatusBadge } from './StatusBadge'

interface ReferenceImplementationPanelProps {
  taskDbId: number
}

export function ReferenceImplementationPanel({
  taskDbId,
}: ReferenceImplementationPanelProps) {
  const [refImpl, setRefImpl] = useState<ReferenceImplementation | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isReviewing, setIsReviewing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchReferenceImplementation(taskDbId)
        if (!cancelled) {
          setRefImpl(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load reference implementation.',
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
  }, [taskDbId])

  async function handleGenerate() {
    setIsGenerating(true)
    setError(null)
    try {
      const created = await generateReferenceImplementation(taskDbId)
      setRefImpl(created)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to generate reference implementation.',
      )
    } finally {
      setIsGenerating(false)
    }
  }

  async function handleReview(status: 'approved' | 'rejected') {
    if (!refImpl) return
    setIsReviewing(true)
    setError(null)
    try {
      const updated = await reviewReferenceImplementation(refImpl.id, status)
      setRefImpl(updated)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to update reference implementation status.',
      )
    } finally {
      setIsReviewing(false)
    }
  }

  return (
    <div className="mt-4 rounded-lg border border-indigo-500/30 bg-slate-950/80 p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className="text-sm font-semibold text-indigo-200">
            Reference Implementation
          </h4>
          <p className="text-xs text-slate-400">
            Generated in an isolated Git worktree, tested, and validated before
            human approval.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleGenerate()}
          disabled={isGenerating}
          className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
        >
          {isGenerating
            ? 'Generating & Validating...'
            : refImpl
              ? 'Regenerate Reference'
              : 'Generate Reference'}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300"
        >
          {error}
        </div>
      )}

      {isLoading ? (
        <p className="text-xs text-slate-400">
          Checking reference implementation...
        </p>
      ) : !refImpl ? (
        <p className="text-xs text-slate-400">
          No reference implementation generated yet.
        </p>
      ) : (
        <div className="space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge label="Review" status={refImpl.status} />
              <span
                className={`rounded-full border px-2 py-0.5 ${
                  refImpl.validation_passed
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                    : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                }`}
              >
                Validation: {refImpl.validation_passed ? 'Passed' : 'Failed'}
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 ${
                  refImpl.original_tests_passed
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                    : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                }`}
              >
                Original Tests:{' '}
                {refImpl.original_tests_passed ? 'Passed' : 'Failed'}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={
                  isReviewing ||
                  !refImpl.validation_passed ||
                  refImpl.status === 'approved'
                }
                onClick={() => void handleReview('approved')}
                className="rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
              >
                Approve Reference
              </button>
              <button
                type="button"
                disabled={isReviewing || refImpl.status === 'rejected'}
                onClick={() => void handleReview('rejected')}
                className="rounded border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 font-semibold text-rose-300 hover:bg-rose-500/20 disabled:opacity-40"
              >
                Reject
              </button>
            </div>
          </div>

          {refImpl.error_message && (
            <div className="rounded border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-rose-300">
              {refImpl.error_message}
            </div>
          )}

          {refImpl.implementation_summary && (
            <p className="text-slate-300">{refImpl.implementation_summary}</p>
          )}

          <div className="flex flex-wrap gap-4 font-mono text-slate-400">
            <span>
              Start Commit: {refImpl.starting_commit_hash.slice(0, 12)}
            </span>
            {refImpl.reference_commit_hash && (
              <span>
                Ref Commit: {refImpl.reference_commit_hash.slice(0, 12)}
              </span>
            )}
          </div>

          {refImpl.changed_files.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              <span className="text-slate-400">Changed files:</span>
              {refImpl.changed_files.map((f) => (
                <code
                  key={f}
                  className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 text-indigo-300"
                >
                  {f}
                </code>
              ))}
            </div>
          )}

          {refImpl.patch_content && (
            <details className="rounded border border-slate-800 bg-slate-900/80 p-2">
              <summary className="cursor-pointer font-medium text-slate-200">
                Inspect Unified Git Patch
              </summary>
              <pre className="mt-2 max-h-72 overflow-auto rounded bg-slate-950 p-3 font-mono text-[11px] text-slate-200">
                {refImpl.patch_content}
              </pre>
            </details>
          )}

          {refImpl.test_output && (
            <details className="rounded border border-slate-800 bg-slate-900/80 p-2">
              <summary className="cursor-pointer font-medium text-slate-200">
                Original Test Output
              </summary>
              <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
                {refImpl.test_output}
              </pre>
            </details>
          )}
        </div>
      )}
    </div>
  )
}
