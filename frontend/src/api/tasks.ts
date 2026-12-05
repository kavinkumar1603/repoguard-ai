import { ApiError } from './repositories'
import type {
  FeatureTask,
  TaskGenerationResponse,
  TaskReviewStatus,
} from '../types/task'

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

export async function fetchRepositoryTasks(
  repoId: number,
): Promise<FeatureTask[]> {
  const response = await fetch(`${API_BASE_URL}/api/repositories/${repoId}/tasks`)
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function generateRepositoryTasks(
  repoId: number,
  maxTasks: number,
  focusArea: string,
): Promise<TaskGenerationResponse> {
  const response = await fetch(
    `${API_BASE_URL}/api/repositories/${repoId}/tasks/generate`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        max_tasks: maxTasks,
        focus_area: focusArea.trim() || null,
      }),
    },
  )
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}

export async function reviewFeatureTask(
  taskDbId: number,
  status: TaskReviewStatus,
): Promise<FeatureTask> {
  const response = await fetch(`${API_BASE_URL}/api/tasks/${taskDbId}/review`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status)
  }
  return response.json()
}
