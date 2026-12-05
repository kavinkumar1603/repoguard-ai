import { useCallback, useEffect, useState } from 'react'
import {
  ApiError,
  connectRepository,
  deleteRepository,
  fetchRepositories,
} from './api/repositories'
import { AgentBenchmarkPage } from './components/AgentBenchmarkPage'
import { ConnectRepositoryForm } from './components/ConnectRepositoryForm'
import { RepositoryAnalysisPage } from './components/RepositoryAnalysisPage'
import { RepositoryList } from './components/RepositoryList'
import { TaskReviewPage } from './components/TaskReviewPage'
import { TestSuitePage } from './components/TestSuitePage'
import type { Repository } from './types/repository'
import type { FeatureTask } from './types/task'

type ActiveView =
  | { page: 'list' }
  | { page: 'analysis'; repo: Repository }
  | { page: 'tasks'; repo: Repository }
  | { page: 'tests'; repo: Repository; task: FeatureTask }
  | { page: 'agents'; repo: Repository; task: FeatureTask }

function App() {
  const [repositories, setRepositories] = useState<Repository[]>([])
  const [activeView, setActiveView] = useState<ActiveView>({ page: 'list' })
  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [serverError, setServerError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const loadRepositories = useCallback(async () => {
    try {
      const data = await fetchRepositories()
      setRepositories(data)
      setLoadError(null)
    } catch (err) {
      setLoadError(
        err instanceof ApiError
          ? err.message
          : 'Unable to reach the RepoGuard AI backend.',
      )
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    async function initLoad() {
      try {
        const data = await fetchRepositories()
        if (!cancelled) {
          setRepositories(data)
          setLoadError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setLoadError(
            err instanceof ApiError
              ? err.message
              : 'Unable to reach the RepoGuard AI backend.',
          )
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false)
        }
      }
    }
    void initLoad()
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    const hasActiveClone = repositories.some(
      (repo) =>
        repo.clone_status === 'pending' || repo.clone_status === 'cloning',
    )
    if (!hasActiveClone) return

    const timer = window.setInterval(() => {
      void loadRepositories()
    }, 2000)

    return () => window.clearInterval(timer)
  }, [repositories, loadRepositories])

  async function handleConnect(url: string) {
    setIsSubmitting(true)
    setServerError(null)
    try {
      const created = await connectRepository(url)
      setRepositories((prev) => [created, ...prev])
    } catch (err) {
      setServerError(
        err instanceof ApiError
          ? err.message
          : 'Failed to connect repository. Please try again.',
      )
      throw err
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleDelete(id: number) {
    setDeletingId(id)
    try {
      await deleteRepository(id)
      setRepositories((prev) => prev.filter((repo) => repo.id !== id))
    } catch (err) {
      setLoadError(
        err instanceof ApiError ? err.message : 'Failed to remove repository.',
      )
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/60">
        <div className="mx-auto max-w-4xl px-6 py-5 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">
              RepoGuard AI
            </h1>
            <p className="text-xs text-slate-400">Repository Management</p>
          </div>
          <button
            type="button"
            onClick={() => void loadRepositories()}
            className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:border-slate-500 hover:text-white"
          >
            Refresh
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-8 space-y-6">
        {activeView.page === 'analysis' ? (
          <RepositoryAnalysisPage
            repository={activeView.repo}
            onBack={() => setActiveView({ page: 'list' })}
            onAnalysisStatusChange={() => void loadRepositories()}
          />
        ) : activeView.page === 'tasks' ? (
          <TaskReviewPage
            repository={activeView.repo}
            onBack={() => setActiveView({ page: 'list' })}
            onSelectForTests={(task) =>
              setActiveView({ page: 'tests', repo: activeView.repo, task })
            }
            onSelectForAgents={(task) =>
              setActiveView({ page: 'agents', repo: activeView.repo, task })
            }
          />
        ) : activeView.page === 'tests' ? (
          <TestSuitePage
            task={activeView.task}
            onBack={() =>
              setActiveView({ page: 'tasks', repo: activeView.repo })
            }
          />
        ) : activeView.page === 'agents' ? (
          <AgentBenchmarkPage
            task={activeView.task}
            onBack={() =>
              setActiveView({ page: 'tasks', repo: activeView.repo })
            }
          />
        ) : (
          <>
            <ConnectRepositoryForm
              onConnect={handleConnect}
              isSubmitting={isSubmitting}
              serverError={serverError}
              onClearError={() => setServerError(null)}
            />

            {loadError && (
              <div
                role="alert"
                className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
              >
                {loadError}
              </div>
            )}

            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
                  Connected Repositories ({repositories.length})
                </h2>
              </div>
              <RepositoryList
                repositories={repositories}
                isLoading={isLoading}
                onDelete={handleDelete}
                onSelectForAnalysis={(repo) =>
                  setActiveView({ page: 'analysis', repo })
                }
                onSelectForTasks={(repo) =>
                  setActiveView({ page: 'tasks', repo })
                }
                deletingId={deletingId}
              />
            </section>
          </>
        )}
      </main>
    </div>
  )
}

export default App
