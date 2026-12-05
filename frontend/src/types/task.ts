export type TaskComplexity = 'low' | 'medium' | 'high'

export type TaskReviewStatus = 'pending_review' | 'approved' | 'rejected'

export interface AIUsageSummary {
  model_name: string
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
}

export interface FeatureTask {
  id: number
  repository_id: number
  analysis_id: number
  task_id: string
  title: string
  description: string
  starting_commit_hash: string
  functional_requirements: string[]
  acceptance_criteria: string[]
  edge_cases: string[]
  technical_constraints: string[]
  relevant_files: string[]
  unchanged_functionality: string[]
  expected_behavior: string
  estimated_complexity: TaskComplexity
  status: TaskReviewStatus
  model_name: string | null
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  created_at: string
  updated_at: string
}

export interface TaskGenerationResponse {
  tasks: FeatureTask[]
  rejected_count: number
  rejected_reasons: string[]
  usage: AIUsageSummary
}
