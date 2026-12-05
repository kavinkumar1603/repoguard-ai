export interface BenchmarkPackage {
  id: number
  task_id: number
  repository_id: number
  reference_implementation_id: number
  test_suite_id: number
  package_code: string
  archive_path: string
  archive_sha256: string
  package_manifest: Record<string, unknown>
  validation_passed: boolean
  independent_execution_verified: boolean
  validation_report: Record<string, unknown>
  status: string
  error_message: string | null
  created_at: string
  updated_at: string
}
