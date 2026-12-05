import { ApiError } from './repositories'
import type { ReferenceImplementation } from '../types/referenceImplementation'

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

export async function fetchReferenceImplementation(
  taskDbId: number,
): Promise<ReferenceImplementation | null> {
  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskDbId}/reference-implementation`,
  )
  if (response.status === 404) {
    return null
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function generateReferenceImplementation(
  taskDbId: number,
): Promise<ReferenceImplementation> {
  const response = await fetch(
    `${API_BASE_URL}/api/tasks/${taskDbId}/reference-implementation`,
    { method: 'POST' },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function reviewReferenceImplementation(
  refId: number,
  status: 'approved' | 'rejected' | 'pending_review',
): Promise<ReferenceImplementation> {
  const response = await fetch(
    `${API_BASE_URL}/api/reference-implementations/${refId}/review`,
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
