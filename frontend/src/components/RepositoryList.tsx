import type { Repository } from '../types/repository'
import { StatusBadge } from './StatusBadge'

interface RepositoryListProps {
  repositories: Repository[]
  isLoading: boolean
  onDelete: (id: number) => Promise<void>
  onSelectForAnalysis: (repo: Repository) => void
  onSelectForTasks: (repo: Repository) => void
  deletingId: number | null
}

function formatHash(hash: string | null): string {
  if (!hash) return 'Pending'
  return hash.slice(0, 12)
}

export function RepositoryList({
  repositories,
  isLoading,
  onDelete,
  onSelectForAnalysis,
  onSelectForTasks,
  deletingId,
}: RepositoryListProps) {
  if (isLoading) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
        Loading connected repositories...
      </div>
    )
  }

  if (repositories.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-8 text-center text-sm text-slate-400">
        No repositories connected yet. Enter a public GitHub URL above to get
        started.
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {repositories.map((repo) => (
        <article
          key={repo.id}
          className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-md space-y-4"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-semibold text-white">
                  {repo.owner} / {repo.name}
                </h3>
              </div>
              <a
                href={repo.url}
                target="_blank"
                rel="noreferrer"
                className="text-xs text-indigo-400 hover:underline break-all"
              >
                {repo.url}
              </a>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge label="Clone" status={repo.clone_status} />
              <StatusBadge label="Analysis" status={repo.analysis_status} />
              <button
                type="button"
                onClick={() => onSelectForAnalysis(repo)}
                disabled={repo.clone_status !== 'cloned'}
                className="rounded-md bg-indigo-600/90 px-2.5 py-1 text-xs font-medium text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {repo.analysis_status === 'completed'
                  ? 'View Analysis'
                  : 'Analyze'}
              </button>
              <button
                type="button"
                onClick={() => onSelectForTasks(repo)}
                disabled={repo.analysis_status !== 'completed'}
                className="rounded-md bg-emerald-600/90 px-2.5 py-1 text-xs font-medium text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Tasks
              </button>
              <button
                type="button"
                onClick={() => onDelete(repo.id)}
                disabled={deletingId === repo.id}
                className="rounded-md border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:border-rose-500/50 hover:bg-rose-500/10 hover:text-rose-300 disabled:opacity-50"
              >
                {deletingId === repo.id ? 'Removing...' : 'Remove'}
              </button>
            </div>
          </div>

          <dl className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
            <div className="rounded-lg bg-slate-950/70 px-3 py-2 border border-slate-800/80">
              <dt className="text-slate-400">Branch</dt>
              <dd className="mt-0.5 font-mono text-slate-200">
                {repo.branch || 'Pending'}
              </dd>
            </div>
            <div className="rounded-lg bg-slate-950/70 px-3 py-2 border border-slate-800/80">
              <dt className="text-slate-400">Original Commit</dt>
              <dd
                className="mt-0.5 font-mono text-slate-200"
                title={repo.original_commit_hash || undefined}
              >
                {formatHash(repo.original_commit_hash)}
              </dd>
            </div>
            <div className="rounded-lg bg-slate-950/70 px-3 py-2 border border-slate-800/80">
              <dt className="text-slate-400">Latest Commit</dt>
              <dd
                className="mt-0.5 font-mono text-slate-200"
                title={repo.latest_commit_hash || undefined}
              >
                {formatHash(repo.latest_commit_hash)}
              </dd>
            </div>
          </dl>

          {repo.error_message && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {repo.error_message}
            </div>
          )}
        </article>
      ))}
    </div>
  )
}
