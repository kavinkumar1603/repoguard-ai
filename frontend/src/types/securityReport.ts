export interface SecurityFinding {
  tool: string
  rule_id: string
  severity: string
  category: string
  file: string
  line: number
  message: string
  attribution: 'newly_introduced' | 'pre_existing' | 'inconclusive'
}

export interface DependencyDelta {
  ecosystem: string
  package: string
  version: string
}

export interface AuthChange {
  file: string
  change_type: string
  keyword: string
  line_preview: string
}

export interface SecurityQualityReport {
  id: number
  agent_run_id: number
  task_id: number
  starting_commit_hash: string
  agent_commit_hash: string
  status: string
  tools_used: string[]
  modified_files: string[]
  added_dependencies: DependencyDelta[]
  removed_dependencies: DependencyDelta[]
  auth_changes: AuthChange[]
  findings: SecurityFinding[]
  newly_introduced_count: number
  pre_existing_count: number
  inconclusive_count: number
  disclaimer: string
  error_message: string | null
  created_at: string
  updated_at: string
}
