export interface TestCaseSpec {
  name: string
  category: string
  description: string
}

export interface MutationResult {
  file: string
  description: string
  killed: boolean
}

export interface TestSuite {
  id: number
  task_id: number
  repository_id: number
  starting_commit_hash: string
  reference_commit_hash: string
  framework: string
  functional_test_file: string
  functional_test_code: string
  functional_test_cases: TestCaseSpec[]
  regression_test_file: string
  regression_test_code: string
  regression_test_cases: TestCaseSpec[]
  reference_functional_passed: boolean
  reference_regression_passed: boolean
  original_functional_failed: boolean
  original_regression_passed: boolean
  mutations_total: number
  mutations_killed: number
  mutation_score: number
  mutation_results: MutationResult[]
  execution_logs: Record<string, string> | null
  validation_passed: boolean
  status: 'pending_review' | 'approved' | 'rejected' | 'failed'
  error_message: string | null
  model_name: string | null
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  created_at: string
  updated_at: string
}
