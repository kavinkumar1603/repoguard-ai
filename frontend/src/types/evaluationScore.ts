export interface ScoringWeights {
  feature_correctness: number
  regression_safety: number
  security: number
  architecture_consistency: number
  code_change_efficiency: number
}

export interface EvaluationScore {
  id: number
  agent_run_id: number
  task_id: number
  execution_report_id: number
  security_report_id: number
  feature_correctness_score: number
  regression_safety_score: number
  security_score: number
  architecture_consistency_score: number
  code_change_efficiency_score: number
  total_score: number
  critical_security_failure: boolean
  critical_regression_failure: boolean
  weights_used: Record<string, number>
  explanations: Record<string, string>
  scoring_evidence: Record<string, unknown>
  created_at: string
  updated_at: string
}
