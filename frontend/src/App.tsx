import { useCallback, useEffect, useState } from 'react'
import {
  ApiError,
  connectRepository,
  deleteRepository,
  fetchRepositories,
} from './api/repositories'
import { fetchRepositoryTasks } from './api/tasks'
import { AgentBenchmarkPage } from './components/AgentBenchmarkPage'
import { ConnectRepositoryForm } from './components/ConnectRepositoryForm'
import { RepositoryAnalysisPage } from './components/RepositoryAnalysisPage'
import { RepositoryList } from './components/RepositoryList'
import { SidebarNav } from './components/SidebarNav'
import { PAGE_TITLES, type PageId } from './types/navigation'
import { TaskReviewPage } from './components/TaskReviewPage'
import { TestSuitePage } from './components/TestSuitePage'
import { AgentComparisonPage } from './components/pages/AgentComparisonPage'
import { OverviewDashboardPage } from './components/pages/OverviewDashboardPage'
import {
  EvaluationReportsPage,
  PackageExportPage,
  ReferenceReviewPage,
  SecurityAnalysisPage,
} from './components/pages/StandaloneModulePages'
import { TaskDetailsPage } from './components/pages/TaskDetailsPage'
import { EmptyState, ErrorAlert } from './components/ui/DataState'
import type { Repository } from './types/repository'
import type { FeatureTask } from './types/task'

function App() {
  const [activePage, setActivePage] = useState<PageId>('overview')
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  const [repositories, setRepositories] = useState<Repository[]>([])
  const [selectedRepoId, setSelectedRepoId] = useState<number | null>(null)
  const [tasks, setTasks] = useState<FeatureTask[]>([])
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null)

  const [isLoading, setIsLoading] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [serverError, setServerError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const selectedRepo =
    repositories.find((r) => r.id === selectedRepoId) ?? repositories[0] ?? null
  const selectedTask =
    tasks.find((t) => t.id === selectedTaskId) ?? tasks[0] ?? null

  const loadRepositories = useCallback(async () => {
    try {
      const data = await fetchRepositories()
      setRepositories(data)
      setSelectedRepoId((prev) => prev ?? data[0]?.id ?? null)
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
    async function initRepos() {
      try {
        const data = await fetchRepositories()
        if (!cancelled) {
          setRepositories(data)
          setSelectedRepoId((prev) => prev ?? data[0]?.id ?? null)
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
        if (!cancelled) setIsLoading(false)
      }
    }
    void initRepos()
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

  const activeRepoId = selectedRepo?.id ?? null

  useEffect(() => {
    if (activeRepoId === null) return
    const repoId = activeRepoId
    let cancelled = false
    async function loadTasks() {
      try {
        const data = await fetchRepositoryTasks(repoId)
        if (!cancelled) {
          setTasks(data)
          setSelectedTaskId((prev) =>
            data.some((t) => t.id === prev) ? prev : (data[0]?.id ?? null),
          )
        }
      } catch {
        if (!cancelled) setTasks([])
      }
    }
    void loadTasks()
    return () => {
      cancelled = true
    }
  }, [activeRepoId, activePage])

  async function handleConnect(url: string) {
    setIsSubmitting(true)
    setServerError(null)
    try {
      const created = await connectRepository(url)
      setRepositories((prev) => [created, ...prev])
      setSelectedRepoId(created.id)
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
      if (selectedRepoId === id) {
        setSelectedRepoId(null)
      }
    } catch (err) {
      setLoadError(
        err instanceof ApiError ? err.message : 'Failed to remove repository.',
      )
    } finally {
      setDeletingId(null)
    }
  }

  function navigateTo(page: PageId) {
    setActivePage(page)
    setMobileNavOpen(false)
  }

  function renderPage() {
    switch (activePage) {
      case 'overview':
        return <OverviewDashboardPage onNavigate={navigateTo} />

      case 'repositories':
        return (
          <div className="space-y-6">
            <ConnectRepositoryForm
              onConnect={handleConnect}
              isSubmitting={isSubmitting}
              serverError={serverError}
              onClearError={() => setServerError(null)}
            />
            {loadError && <ErrorAlert message={loadError} />}
            <section className="space-y-3">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
                Connected Repositories ({repositories.length})
              </h2>
              <RepositoryList
                repositories={repositories}
                isLoading={isLoading}
                onDelete={handleDelete}
                onSelectForAnalysis={(repo) => {
                  setSelectedRepoId(repo.id)
                  navigateTo('analysis')
                }}
                onSelectForTasks={(repo) => {
                  setSelectedRepoId(repo.id)
                  navigateTo('task-generation')
                }}
                deletingId={deletingId}
              />
            </section>
          </div>
        )

      case 'analysis':
        return selectedRepo ? (
          <RepositoryAnalysisPage
            repository={selectedRepo}
            onBack={() => navigateTo('repositories')}
            onAnalysisStatusChange={() => void loadRepositories()}
          />
        ) : (
          <EmptyState
            title="No Repository Selected"
            description="Connect or select a repository in Repository Management to run or view architecture analysis."
          />
        )

      case 'task-generation':
        return selectedRepo ? (
          <TaskReviewPage
            repository={selectedRepo}
            onBack={() => navigateTo('repositories')}
            onSelectForDetails={(task) => {
              setSelectedTaskId(task.id)
              navigateTo('task-details')
            }}
            onSelectForTests={(task) => {
              setSelectedTaskId(task.id)
              navigateTo('test-results')
            }}
            onSelectForAgents={(task) => {
              setSelectedTaskId(task.id)
              navigateTo('agent-config')
            }}
          />
        ) : (
          <EmptyState
            title="No Repository Selected"
            description="Connect and analyze a repository first to generate feature-development tasks."
          />
        )

      case 'task-details':
        return (
          <TaskDetailsPage
            task={selectedTask}
            onTaskUpdated={(updated) => {
              setTasks((prev) =>
                prev.map((t) => (t.id === updated.id ? updated : t)),
              )
            }}
            onNavigate={navigateTo}
          />
        )

      case 'reference-review':
        return <ReferenceReviewPage task={selectedTask} />

      case 'test-results':
        return selectedTask ? (
          <TestSuitePage
            task={selectedTask}
            onBack={() => navigateTo('task-generation')}
          />
        ) : (
          <EmptyState
            title="No Feature Task Selected"
            description="Select an approved task to view or generate its functional and regression test results."
          />
        )

      case 'agent-config':
        return selectedTask ? (
          <AgentBenchmarkPage
            task={selectedTask}
            onBack={() => navigateTo('task-generation')}
          />
        ) : (
          <EmptyState
            title="No Feature Task Selected"
            description="Select an approved task to configure and execute AI coding agents."
          />
        )

      case 'agent-comparison':
        return <AgentComparisonPage task={selectedTask} />

      case 'security-analysis':
        return <SecurityAnalysisPage task={selectedTask} />

      case 'evaluation-reports':
        return <EvaluationReportsPage task={selectedTask} />

      case 'package-export':
        return <PackageExportPage task={selectedTask} />
    }
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:border-r lg:border-zinc-800/80 lg:bg-zinc-950 lg:p-4 lg:shrink-0 lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto">
        <div className="flex items-center gap-2.5 px-2.5 pb-4 mb-5 border-b border-zinc-800/80">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 shadow-sm shadow-indigo-500/25">
            <svg
              className="h-4 w-4 text-white"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"
              />
            </svg>
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-tight text-white">
              RepoGuard AI
            </h1>
            <p className="text-[11px] text-zinc-500">Benchmarking Suite</p>
          </div>
        </div>
        <SidebarNav activePage={activePage} onSelectPage={navigateTo} />
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 border-b border-zinc-800/80 bg-zinc-950/80 backdrop-blur-md px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileNavOpen((prev) => !prev)}
                className="lg:hidden rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
              >
                Menu
              </button>
              <div className="flex items-center gap-2">
                <span className="lg:hidden font-bold text-white text-sm">
                  RepoGuard AI
                </span>
                <span className="lg:hidden text-zinc-600">/</span>
                <span className="text-sm font-semibold text-zinc-200">
                  {PAGE_TITLES[activePage]}
                </span>
              </div>
            </div>

            {/* Active Context Selectors */}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {repositories.length > 0 && (
                <select
                  aria-label="Active repository"
                  value={selectedRepo?.id ?? ''}
                  onChange={(e) => setSelectedRepoId(Number(e.target.value))}
                  className="rounded-lg border border-zinc-800 bg-zinc-900/90 px-2.5 py-1.5 text-zinc-200 focus:border-indigo-500 focus:outline-none"
                >
                  {repositories.map((r) => (
                    <option key={r.id} value={r.id}>
                      Repo: {r.owner}/{r.name}
                    </option>
                  ))}
                </select>
              )}

              {tasks.length > 0 && (
                <select
                  aria-label="Active task"
                  value={selectedTask?.id ?? ''}
                  onChange={(e) => setSelectedTaskId(Number(e.target.value))}
                  className="rounded-lg border border-zinc-800 bg-zinc-900/90 px-2.5 py-1.5 text-zinc-200 max-w-xs focus:border-indigo-500 focus:outline-none"
                >
                  {tasks.map((t) => (
                    <option key={t.id} value={t.id}>
                      Task: {t.task_id} ({t.status})
                    </option>
                  ))}
                </select>
              )}

              <button
                type="button"
                onClick={() => void loadRepositories()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 font-medium text-zinc-300 transition hover:border-zinc-700 hover:bg-zinc-800 hover:text-white"
              >
                <svg
                  className="h-3.5 w-3.5"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                  aria-hidden="true"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
                  />
                </svg>
                <span>Refresh</span>
              </button>
            </div>
          </div>

          {mobileNavOpen && (
            <div className="mt-3 pt-3 border-t border-zinc-800 lg:hidden">
              <SidebarNav activePage={activePage} onSelectPage={navigateTo} />
            </div>
          )}
        </header>

        <main className="flex-1 mx-auto w-full max-w-6xl px-4 py-7 sm:px-8">
          {renderPage()}
        </main>
      </div>
    </div>
  )
}

export default App
