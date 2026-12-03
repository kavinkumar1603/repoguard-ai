import { useEffect, useState } from 'react'
import {
  fetchRepositoryAnalysis,
  startRepositoryAnalysis,
} from '../api/analysis'
import { ApiError } from '../api/repositories'
import type { RepositoryAnalysis } from '../types/analysis'
import type { Repository } from '../types/repository'
import { StatusBadge } from './StatusBadge'

interface RepositoryAnalysisPageProps {
  repository: Repository
  onBack: () => void
  onAnalysisStatusChange: () => void
}

export function RepositoryAnalysisPage({
  repository,
  onBack,
  onAnalysisStatusChange,
}: RepositoryAnalysisPageProps) {
  const [analysis, setAnalysis] = useState<RepositoryAnalysis | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isStarting, setIsStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setIsLoading(true)
      try {
        const result = await fetchRepositoryAnalysis(repository.id)
        if (!cancelled) {
          setAnalysis(result)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiError
              ? err.message
              : 'Failed to load repository analysis.',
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

  useEffect(() => {
    if (
      !analysis ||
      (analysis.status !== 'pending' && analysis.status !== 'analyzing')
    ) {
      return
    }
    const timer = window.setInterval(async () => {
      try {
        const updated = await fetchRepositoryAnalysis(repository.id)
        if (updated) {
          setAnalysis(updated)
          if (updated.status === 'completed' || updated.status === 'failed') {
            onAnalysisStatusChange()
          }
        }
      } catch {
        // Keep polling transiently
      }
    }, 2000)

    return () => window.clearInterval(timer)
  }, [analysis, repository.id, onAnalysisStatusChange])

  async function handleStartAnalysis() {
    setIsStarting(true)
    setError(null)
    try {
      const started = await startRepositoryAnalysis(repository.id)
      setAnalysis(started)
      onAnalysisStatusChange()
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Failed to start repository analysis.',
      )
    } finally {
      setIsStarting(false)
    }
  }

  const report = analysis?.report_json
  const isAnalyzing =
    isStarting ||
    analysis?.status === 'pending' ||
    analysis?.status === 'analyzing'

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
            {repository.owner} / {repository.name}
          </h2>
          <p className="text-xs text-slate-400 font-mono">
            Branch: {repository.branch || 'N/A'} &middot; Commit:{' '}
            {repository.latest_commit_hash?.slice(0, 12) || 'N/A'}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <StatusBadge
            label="Analysis"
            status={analysis?.status || repository.analysis_status}
          />
          <button
            type="button"
            onClick={handleStartAnalysis}
            disabled={isAnalyzing || repository.clone_status !== 'cloned'}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isAnalyzing
              ? 'Analyzing...'
              : report
                ? 'Re-run Analysis'
                : 'Start Analysis'}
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

      {analysis?.status === 'failed' && analysis.error_message && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
        >
          Analysis failed: {analysis.error_message}
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-10 text-center text-sm text-slate-400">
          Loading analysis results...
        </div>
      ) : isAnalyzing && !report ? (
        <div className="rounded-xl border border-sky-500/30 bg-sky-500/10 p-10 text-center space-y-2">
          <p className="text-sm font-medium text-sky-300">
            Analyzing repository structure, AST symbols, endpoints, and tests...
          </p>
          <p className="text-xs text-slate-400">
            This page updates automatically when the report is ready.
          </p>
        </div>
      ) : !report ? (
        <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-10 text-center text-sm text-slate-400">
          No analysis has been run for this repository yet. Click{' '}
          <strong className="text-slate-200">Start Analysis</strong> to inspect
          its architecture.
        </div>
      ) : (
        <div className="space-y-6">
          {/* Summary */}
          <section className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Files</p>
              <p className="mt-1 text-2xl font-bold text-white">
                {report.summary.total_files}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Directories</p>
              <p className="mt-1 text-2xl font-bold text-white">
                {report.summary.total_directories}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Primary Language</p>
              <p className="mt-1 text-lg font-semibold text-white">
                {report.summary.primary_language || 'N/A'}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">API Endpoints</p>
              <p className="mt-1 text-2xl font-bold text-white">
                {report.api_endpoints.length}
              </p>
            </div>
          </section>

          {/* Languages & Frameworks */}
          <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">Languages</h3>
              <div className="flex flex-wrap gap-2">
                {Object.entries(report.summary.languages).map(([lang, count]) => (
                  <span
                    key={lang}
                    className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-200"
                  >
                    {lang}: <span className="font-mono text-indigo-300">{count}</span>
                  </span>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Frameworks &amp; Libraries
              </h3>
              {report.summary.frameworks.length === 0 ? (
                <p className="text-xs text-slate-400">No frameworks detected.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {report.summary.frameworks.map((fw) => (
                    <span
                      key={fw}
                      className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-xs text-indigo-300"
                    >
                      {fw}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* Entry Points & Tests */}
          <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">Entry Points</h3>
              {report.entry_points.length === 0 ? (
                <p className="text-xs text-slate-400">No entry points detected.</p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {report.entry_points.map((ep) => (
                    <li
                      key={ep.path}
                      className="rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2"
                    >
                      <div className="font-mono text-slate-200">{ep.path}</div>
                      <div className="text-slate-400">{ep.reason}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Tests &amp; Commands
              </h3>
              <div className="text-xs text-slate-400 space-y-2">
                <div>
                  Frameworks:{' '}
                  <span className="text-slate-200">
                    {report.tests.test_frameworks.join(', ') || 'None detected'}
                  </span>
                </div>
                {report.tests.test_commands.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {report.tests.test_commands.map((cmd) => (
                      <code
                        key={cmd}
                        className="rounded bg-slate-950 px-2 py-1 text-emerald-300 border border-slate-800"
                      >
                        {cmd}
                      </code>
                    ))}
                  </div>
                )}
                <div>
                  Test files ({report.tests.test_files.length}):{' '}
                  <span className="font-mono text-slate-300">
                    {report.tests.test_files.slice(0, 6).join(', ') || 'None'}
                  </span>
                </div>
              </div>
            </div>
          </section>

          {/* API Endpoints */}
          <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              API Endpoints ({report.api_endpoints.length})
            </h3>
            {report.api_endpoints.length === 0 ? (
              <p className="text-xs text-slate-400">No API endpoints detected.</p>
            ) : (
              <div className="max-h-64 overflow-y-auto space-y-2 text-xs">
                {report.api_endpoints.map((ep, idx) => (
                  <div
                    key={`${ep.method}-${ep.path}-${ep.file}-${idx}`}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2"
                  >
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-mono font-semibold text-indigo-300">
                        {ep.method}
                      </span>
                      <span className="font-mono text-slate-100">{ep.path}</span>
                    </div>
                    <span className="font-mono text-slate-400">
                      {ep.file}:{ep.line}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Database Models & Symbols */}
          <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Database Models &amp; Schemas ({report.database_models.length})
              </h3>
              {report.database_models.length === 0 ? (
                <p className="text-xs text-slate-400">No models detected.</p>
              ) : (
                <ul className="max-h-56 overflow-y-auto space-y-2 text-xs">
                  {report.database_models.map((m, idx) => (
                    <li
                      key={`${m.name}-${m.file}-${idx}`}
                      className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2"
                    >
                      <span className="font-mono text-slate-100">{m.name}</span>
                      <span className="text-slate-400">
                        {m.kind} ({m.file}:{m.line})
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Extracted Symbols
              </h3>
              <p className="text-xs text-slate-400">
                Classes:{' '}
                <strong className="text-slate-200">
                  {report.symbols.classes.length}
                </strong>{' '}
                &middot; Functions:{' '}
                <strong className="text-slate-200">
                  {report.symbols.functions.length}
                </strong>{' '}
                &middot; Files with imports:{' '}
                <strong className="text-slate-200">{report.imports.length}</strong>
              </p>
              <div className="max-h-48 overflow-y-auto space-y-1.5 text-xs font-mono text-slate-300">
                {report.symbols.functions.slice(0, 25).map((fn, idx) => (
                  <div
                    key={`${fn.name}-${fn.file}-${idx}`}
                    className="flex justify-between border-b border-slate-800/60 pb-1"
                  >
                    <span>
                      {fn.is_async ? 'async ' : ''}
                      {fn.name}()
                    </span>
                    <span className="text-slate-500">
                      {fn.file}:{fn.line}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
