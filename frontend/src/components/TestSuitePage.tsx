import { useEffect, useState } from 'react'
import { ApiError } from '../api/repositories'
import {
  fetchTestSuite,
  generateTestSuite,
  reviewTestSuite,
} from '../api/testSuites'
import type { FeatureTask } from '../types/task'
import type { TestSuite } from '../types/testSuite'
import { StatusBadge } from './StatusBadge'

interface TestSuitePageProps {
  task: FeatureTask
  onBack: () => void
}

function VerificationPill({
  label,
  passed,
  passText = 'Passed',
  failText = 'Failed',
}: {
  label: string
  passed: boolean
  passText?: string
  failText?: string
}) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
      <div className="text-xs text-slate-400">{label}</div>
      <div
        className={`mt-1 text-sm font-semibold ${
          passed ? 'text-emerald-300' : 'text-rose-300'
        }`}
      >
        {passed ? passText : failText}
      </div>
    </div>
  )
}

export function TestSuitePage({ task, onBack }: TestSuitePageProps) {
  const [suite, setSuite] = useState<TestSuite | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isReviewing, setIsReviewing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const data = await fetchTestSuite(task.id)
        if (!cancelled) {
          setSuite(data)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load test suite.',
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

  async function handleGenerate() {
    setIsGenerating(true)
    setError(null)
    try {
      const created = await generateTestSuite(task.id)
      setSuite(created)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to generate test suite.',
      )
    } finally {
      setIsGenerating(false)
    }
  }

  async function handleReview(status: 'approved' | 'rejected') {
    if (!suite) return
    setIsReviewing(true)
    setError(null)
    try {
      const updated = await reviewTestSuite(suite.id, status)
      setSuite(updated)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to update test suite status.',
      )
    } finally {
      setIsReviewing(false)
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
            Automated Test Suite &mdash; {task.task_id}
          </h2>
          <p className="text-xs text-slate-400">{task.title}</p>
        </div>

        <div className="flex items-center gap-3">
          {suite && <StatusBadge label="Suite" status={suite.status} />}
          <button
            type="button"
            onClick={() => void handleGenerate()}
            disabled={isGenerating}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
          >
            {isGenerating
              ? 'Generating & Validating...'
              : suite
                ? 'Regenerate Test Suite'
                : 'Generate Test Suite'}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
        >
          {error}
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-10 text-center text-sm text-slate-400">
          Loading test suite results...
        </div>
      ) : !suite ? (
        <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-10 text-center text-sm text-slate-400">
          No test suite generated yet. Generate and validate a Reference
          Implementation first, then click{' '}
          <strong className="text-slate-200">Generate Test Suite</strong>.
        </div>
      ) : (
        <div className="space-y-6">
          {suite.error_message && (
            <div
              role="alert"
              className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
            >
              {suite.error_message}
            </div>
          )}

          {/* Dual-worktree & Mutation summary */}
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold text-white">
                  Dual-Worktree &amp; Mutation Verification ({suite.framework})
                </h3>
                <p className="text-xs text-slate-400">
                  Tests are verified independently against both the reference
                  and original commits, plus controlled mutants.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={
                    isReviewing ||
                    !suite.validation_passed ||
                    suite.status === 'approved'
                  }
                  onClick={() => void handleReview('approved')}
                  className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
                >
                  Approve Test Suite
                </button>
                <button
                  type="button"
                  disabled={isReviewing || suite.status === 'rejected'}
                  onClick={() => void handleReview('rejected')}
                  className="rounded-md border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/20 disabled:opacity-40"
                >
                  Reject
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <VerificationPill
                label="Ref Functional"
                passed={suite.reference_functional_passed}
              />
              <VerificationPill
                label="Ref Regression"
                passed={suite.reference_regression_passed}
              />
              <VerificationPill
                label="Orig Functional"
                passed={suite.original_functional_failed}
                passText="Failed (Expected)"
                failText="Passed (Missed Gap)"
              />
              <VerificationPill
                label="Orig Regression"
                passed={suite.original_regression_passed}
              />
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <div className="text-xs text-slate-400">Mutation Score</div>
                <div className="mt-1 text-sm font-semibold text-indigo-300">
                  {Math.round(suite.mutation_score * 100)}% (
                  {suite.mutations_killed}/{suite.mutations_total})
                </div>
              </div>
            </div>
          </section>

          {/* Functional & Regression Test Cases */}
          <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">
                  A. Functional Tests ({suite.functional_test_cases.length})
                </h3>
                <code className="text-xs text-indigo-300">
                  {suite.functional_test_file}
                </code>
              </div>
              <ul className="space-y-2 text-xs">
                {suite.functional_test_cases.map((tc, i) => (
                  <li
                    key={i}
                    className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-slate-200">
                        {tc.name}
                      </span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                        {tc.category}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-400">{tc.description}</p>
                  </li>
                ))}
              </ul>
              <details className="rounded border border-slate-800 bg-slate-950 p-2 text-xs">
                <summary className="cursor-pointer font-medium text-slate-200">
                  View Functional Test Code
                </summary>
                <pre className="mt-2 max-h-64 overflow-auto font-mono text-[11px] text-slate-200">
                  {suite.functional_test_code}
                </pre>
              </details>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">
                  B. Regression Tests ({suite.regression_test_cases.length})
                </h3>
                <code className="text-xs text-indigo-300">
                  {suite.regression_test_file}
                </code>
              </div>
              <ul className="space-y-2 text-xs">
                {suite.regression_test_cases.map((tc, i) => (
                  <li
                    key={i}
                    className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-slate-200">
                        {tc.name}
                      </span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                        {tc.category}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-400">{tc.description}</p>
                  </li>
                ))}
              </ul>
              <details className="rounded border border-slate-800 bg-slate-950 p-2 text-xs">
                <summary className="cursor-pointer font-medium text-slate-200">
                  View Regression Test Code
                </summary>
                <pre className="mt-2 max-h-64 overflow-auto font-mono text-[11px] text-slate-200">
                  {suite.regression_test_code}
                </pre>
              </details>
            </div>
          </section>

          {/* Mutation Testing Results */}
          {suite.mutation_results.length > 0 && (
            <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Mutation Testing Breakdown
              </h3>
              <div className="space-y-2 text-xs">
                {suite.mutation_results.map((mut, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2"
                  >
                    <div>
                      <span className="font-mono text-indigo-300">
                        {mut.file}
                      </span>
                      <span className="mx-2 text-slate-600">&middot;</span>
                      <span className="text-slate-300">{mut.description}</span>
                    </div>
                    <span
                      className={`rounded-full border px-2 py-0.5 font-medium ${
                        mut.killed
                          ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                          : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                      }`}
                    >
                      {mut.killed ? 'Killed' : 'Survived'}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  )
}
