export type CloneStatus = 'pending' | 'cloning' | 'cloned' | 'failed'

export type AnalysisStatus =
  | 'not_started'
  | 'pending'
  | 'analyzing'
  | 'completed'
  | 'failed'

export interface Repository {
  id: number
  owner: string
  name: string
  url: string
  branch: string | null
  original_commit_hash: string | null
  latest_commit_hash: string | null
  local_path: string | null
  clone_status: CloneStatus
  analysis_status: AnalysisStatus
  error_message: string | null
  created_at: string
  updated_at: string
}
