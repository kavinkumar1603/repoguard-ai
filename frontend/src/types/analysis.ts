export interface AnalysisSummary {
  total_files: number
  total_directories: number
  primary_language: string | null
  languages: Record<string, number>
  frameworks: string[]
  unsupported_files_count: number
}

export interface DiscoveredFileEntry {
  path: string
  language: string
  size_bytes: number
}

export interface DependencyManifest {
  file: string
  ecosystem: string
  dependencies: Record<string, string>
  dev_dependencies: Record<string, string>
  scripts: Record<string, string>
}

export interface EntryPointEntry {
  path: string
  reason: string
}

export interface ApiEndpointEntry {
  method: string
  path: string
  file: string
  line: number
  framework: string
}

export interface DatabaseModelEntry {
  name: string
  file: string
  line: number
  kind: string
}

export interface SymbolClassEntry {
  name: string
  file: string
  line: number
  bases: string[]
}

export interface SymbolFunctionEntry {
  name: string
  file: string
  line: number
  is_async: boolean
}

export interface FileImportsEntry {
  file: string
  imports: string[]
}

export interface RepositoryAnalysisReport {
  summary: AnalysisSummary
  structure: {
    directories: string[]
    files: DiscoveredFileEntry[]
    unsupported_files: Array<{ path: string; extension: string }>
  }
  dependencies: {
    package_managers: string[]
    manifests: DependencyManifest[]
  }
  entry_points: EntryPointEntry[]
  api_endpoints: ApiEndpointEntry[]
  database_models: DatabaseModelEntry[]
  symbols: {
    classes: SymbolClassEntry[]
    functions: SymbolFunctionEntry[]
  }
  imports: FileImportsEntry[]
  tests: {
    test_files: string[]
    test_frameworks: string[]
    test_commands: string[]
  }
}

export interface RepositoryAnalysis {
  id: number
  repository_id: number
  status: 'pending' | 'analyzing' | 'completed' | 'failed'
  analyzed_commit_hash: string | null
  report_json: RepositoryAnalysisReport | null
  error_message: string | null
  created_at: string
  updated_at: string
}
