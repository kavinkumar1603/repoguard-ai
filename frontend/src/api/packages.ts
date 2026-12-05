import { ApiError } from './repositories'
import type { BenchmarkPackage } from '../types/benchmarkPackage'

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

export async function fetchTaskPackage(
  taskDbId: number,
): Promise<BenchmarkPackage | null> {
  const response = await fetch(`${API_BASE_URL}/api/tasks/${taskDbId}/package`)
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function exportTaskPackage(
  taskDbId: number,
): Promise<BenchmarkPackage> {
  const response = await fetch(`${API_BASE_URL}/api/tasks/${taskDbId}/package`, {
    method: 'POST',
  })
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export function getPackageDownloadUrl(packageId: number): string {
  return `${API_BASE_URL}/api/packages/${packageId}/download`
}
