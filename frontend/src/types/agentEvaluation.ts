export interface AgentProviderInfo {
  provider: string
  display_name: string
  default_model: string
}

export interface AgentRunConfig {
  provider: string
  model_name: string | null
  temperature: number
  timeout_seconds: number
}

export interface AgentEvaluationRun {
  id: number
  task_id: number
  repository_id: number
  provider: string
  model_name: string
  starting_commit_hash: string
  agent_commit_hash: string | null
  agent_summary: string | null
  agent_patch: string | null
  modified_files: string[]
  status: 'pending' | 'running' | 'ready_for_evaluation' | 'invalid_patch' | 'timeout' | 'failed'
  error_message: string | null
  execution_time_ms: number | null
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  agent_config: Record<string, unknown> | null
  created_at: string
  updated_at: string
}
