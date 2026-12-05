import { ApiError } from './repositories'
import type { ExecutionReport } from '../types/executionReport'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json()
    if (typeof data?.detail === 'string') return data.detail
  } catch {
    // ignore non-JSON
  }
  return response.statusText || `Request failed with status ${response.status}`
}

export async function fetchExecutionReport(
  runId: number,
): Promise<ExecutionReport | null> {
  const response = await fetch(
    `${API_BASE_URL}/api/agent-runs/${runId}/execution-report`,
  )
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function executeAgentRunInDocker(
  runId: number,
): Promise<ExecutionReport> {
  const response = await fetch(
    `${API_BASE_URL}/api/agent-runs/${runId}/execute`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
