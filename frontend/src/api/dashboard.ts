import { ApiError } from './repositories'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

export interface DashboardOverview {
  counts: {
    repositories_total: number
    repositories_cloned: number
    analyses_completed: number
    tasks_total: number
    tasks_approved: number
    references_approved: number
    test_suites_approved: number
    agent_runs_total: number
    executions_total: number
    security_reports_total: number
    scores_total: number
    packages_total: number
  }
  average_score: number | null
  recent_scores: Array<{
    id: number
    agent_run_id: number
    task_id: number
    total_score: number
    critical_security_failure: boolean
    critical_regression_failure: boolean
    created_at: string
  }>
}

export async function fetchDashboardOverview(): Promise<DashboardOverview> {
  const response = await fetch(`${API_BASE_URL}/api/dashboard/overview`)
  if (!response.ok) {
    throw new ApiError(
      response.statusText || 'Failed to load dashboard overview.',
      response.status,
    )
  }
  return response.json()
}
