import { ApiError } from './repositories'
import type { RepositoryAnalysis } from '../types/analysis'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json()
    if (typeof data?.detail === 'string') return data.detail
  } catch {
    // ignore non-JSON body
  }
  return response.statusText || `Request failed with status ${response.status}`
}

export async function startRepositoryAnalysis(
  repoId: number,
): Promise<RepositoryAnalysis> {
  const response = await fetch(
    `${API_BASE_URL}/api/repositories/${repoId}/analysis`,
    { method: 'POST' },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function fetchRepositoryAnalysis(
  repoId: number,
): Promise<RepositoryAnalysis | null> {
  const response = await fetch(
    `${API_BASE_URL}/api/repositories/${repoId}/analysis`,
  )
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
