import { ApiError } from './repositories'
import type {
  AgentEvaluationRun,
  AgentProviderInfo,
  AgentRunConfig,
} from '../types/agentEvaluation'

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

export async function fetchAgentProviders(): Promise<AgentProviderInfo[]> {
  const response = await fetch(`${API_BASE_URL}/api/agents/providers`)
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function fetchTaskAgentRuns(
  taskDbId: number,
): Promise<AgentEvaluationRun[]> {
  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskDbId}/agent-runs`,
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function executeAgentRun(
  taskDbId: number,
  config: AgentRunConfig,
): Promise<AgentEvaluationRun> {
  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskDbId}/agent-runs`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
