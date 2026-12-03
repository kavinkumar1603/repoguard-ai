import type { Repository } from '../types/repository'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/+$/, '')

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json()
    if (typeof data?.detail === 'string') {
      return data.detail
    }
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg
    }
  } catch {
    // Fall back to status text if response body is not JSON
  }
  return response.statusText || `Request failed with status ${response.status}`
}

export async function fetchRepositories(): Promise<Repository[]> {
  const response = await fetch(`${API_BASE_URL}/api/repositories`)
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status)
  }
  return response.json()
}

export async function connectRepository(url: string): Promise<Repository> {
  const response = await fetch(`${API_BASE_URL}/api/repositories`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
  })
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status)
  }
  return response.json()
}

export async function deleteRepository(id: number): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/repositories/${id}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status)
  }
}
