export type PageId =
  | 'overview'
  | 'repositories'
  | 'analysis'
  | 'task-generation'
  | 'task-details'
  | 'reference-review'
  | 'test-results'
  | 'agent-config'
  | 'agent-comparison'
  | 'security-analysis'
  | 'evaluation-reports'
  | 'package-export'

export const PAGE_TITLES: Record<PageId, string> = {
  overview: 'Overview Dashboard',
  repositories: 'Repository Management',
  analysis: 'Repository Analysis',
  'task-generation': 'Feature Task Generation',
  'task-details': 'Task Details',
  'reference-review': 'Reference Implementation',
  'test-results': 'Test Execution Results',
  'package-export': 'Benchmark Package Export',
  'agent-config': 'AI Agent Configuration',
  'agent-comparison': 'Agent Comparison',
  'security-analysis': 'Security Analysis',
  'evaluation-reports': 'Evaluation Reports',
}
