import { ApiError } from './repositories'
import type { EvaluationScore, ScoringWeights } from '../types/evaluationScore'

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

export async function fetchEvaluationScore(
  runId: number,
): Promise<EvaluationScore | null> {
  const response = await fetch(`${API_BASE_URL}/api/agent-runs/${runId}/score`)
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function computeEvaluationScore(
  runId: number,
  weights?: ScoringWeights,
): Promise<EvaluationScore> {
  const response = await fetch(`${API_BASE_URL}/api/agent-runs/${runId}/score`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(weights ? { weights } : {}),
  })
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
