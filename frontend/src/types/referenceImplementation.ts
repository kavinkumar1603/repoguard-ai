export interface ReferenceImplementation {
  id: number
  task_id: number
  repository_id: number
  starting_commit_hash: string
  reference_commit_hash: string | null
  patch_content: string | null
  implementation_summary: string | null
  changed_files: string[]
  original_tests_passed: boolean
  test_output: string | null
  validation_passed: boolean
  validation_details: Record<string, unknown> | null
  status: 'pending_review' | 'approved' | 'rejected' | 'failed'
  error_message: string | null
  model_name: string | null
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  created_at: string
  updated_at: string
}
