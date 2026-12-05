import { ApiError } from './repositories'
import type { TestSuite } from '../types/testSuite'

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

export async function fetchTestSuite(taskDbId: number): Promise<TestSuite | null> {
  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskDbId}/test-suite`,
  )
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function generateTestSuite(taskDbId: number): Promise<TestSuite> {
  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskDbId}/test-suite`,
    { method: 'POST' },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function reviewTestSuite(
  suiteId: number,
  status: 'approved' | 'rejected' | 'pending_review',
): Promise<TestSuite> {
  const response = await fetch(
    `${API_BASE_URL}/api/test-suites/${suiteId}/review`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
