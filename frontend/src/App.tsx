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
import { type PageId, SidebarNav } from './components/SidebarNav'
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
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:border-r lg:border-slate-800 lg:bg-slate-900/60 lg:p-4 lg:shrink-0">
        <div className="px-3 pb-5 mb-4 border-b border-slate-800">
          <h1 className="text-lg font-bold tracking-tight text-white">
            RepoGuard AI
          </h1>
          <p className="text-[11px] text-slate-400">
            Engineering Benchmark Suite
          </p>
        </div>
        <SidebarNav activePage={activePage} onSelectPage={navigateTo} />
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="border-b border-slate-800 bg-slate-900/60 px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileNavOpen((prev) => !prev)}
                className="lg:hidden rounded-md border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-200"
              >
                Menu
              </button>
              <span className="lg:hidden font-bold text-white text-sm">
                RepoGuard AI
              </span>
            </div>

            {/* Active Context Selectors */}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {repositories.length > 0 && (
                <select
                  aria-label="Active repository"
                  value={selectedRepo?.id ?? ''}
                  onChange={(e) => setSelectedRepoId(Number(e.target.value))}
                  className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-200"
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
                  className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-200 max-w-xs"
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
                className="rounded-md border border-slate-700 px-2.5 py-1.5 font-medium text-slate-300 hover:border-slate-500 hover:text-white"
              >
                Refresh
              </button>
            </div>
          </div>

          {mobileNavOpen && (
            <div className="mt-3 pt-3 border-t border-slate-800 lg:hidden">
              <SidebarNav activePage={activePage} onSelectPage={navigateTo} />
            </div>
          )}
        </header>

        <main className="flex-1 mx-auto w-full max-w-6xl px-4 py-6 sm:px-6">
          {renderPage()}
        </main>
      </div>
    </div>
  )
}

export default App
