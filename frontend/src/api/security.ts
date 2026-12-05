import { ApiError } from './repositories'
import type { SecurityQualityReport } from '../types/securityReport'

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

export async function fetchSecurityReport(
  runId: number,
): Promise<SecurityQualityReport | null> {
  const response = await fetch(
    `${API_BASE_URL}/api/agent-runs/${runId}/security-report`,
  )
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function runSecurityScan(
  runId: number,
): Promise<SecurityQualityReport> {
  const response = await fetch(
    `${API_BASE_URL}/api/agent-runs/${runId}/security-report`,
    { method: 'POST' },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
