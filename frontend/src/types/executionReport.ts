export interface ExecutionReport {
  id: number
  agent_run_id: number
  task_id: number
  test_suite_id: number
  docker_image: string
  status: 'pending' | 'running' | 'passed' | 'failed' | 'timeout'
  original_tests_passed: boolean
  functional_tests_passed: boolean
  regression_tests_passed: boolean
  passed_count: number
  failed_count: number
  error_count: number
  duration_ms: number
  stdout: string | null
  stderr: string | null
  suite_details: Record<string, unknown> | null
  error_message: string | null
  created_at: string
  updated_at: string
}
