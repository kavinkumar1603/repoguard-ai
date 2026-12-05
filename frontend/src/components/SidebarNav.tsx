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

interface NavGroup {
  title: string
  items: Array<{ id: PageId; label: string }>
}

const NAV_GROUPS: NavGroup[] = [
  {
    title: 'Platform',
    items: [{ id: 'overview', label: 'Overview Dashboard' }],
  },
  {
    title: 'Repository & Intelligence',
    items: [
      { id: 'repositories', label: 'Repository Management' },
      { id: 'analysis', label: 'Repository Analysis' },
    ],
  },
  {
    title: 'Task & Benchmark Authoring',
    items: [
      { id: 'task-generation', label: 'Feature Task Generation' },
      { id: 'task-details', label: 'Task Details' },
      { id: 'reference-review', label: 'Reference Implementation' },
      { id: 'test-results', label: 'Test Execution Results' },
      { id: 'package-export', label: 'Benchmark Package Export' },
    ],
  },
  {
    title: 'Agent Benchmarking & Scoring',
    items: [
      { id: 'agent-config', label: 'AI Agent Configuration' },
      { id: 'agent-comparison', label: 'Agent Comparison' },
      { id: 'security-analysis', label: 'Security Analysis' },
      { id: 'evaluation-reports', label: 'Evaluation Reports' },
    ],
  },
]

interface SidebarNavProps {
  activePage: PageId
  onSelectPage: (page: PageId) => void
}

export function SidebarNav({ activePage, onSelectPage }: SidebarNavProps) {
  return (
    <nav className="space-y-5" aria-label="Primary Navigation">
      {NAV_GROUPS.map((group) => (
        <div key={group.title} className="space-y-1.5">
          <h2 className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {group.title}
          </h2>
          <ul className="space-y-0.5">
            {group.items.map((item) => {
              const isActive = activePage === item.id
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => onSelectPage(item.id)}
                    className={`w-full rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                      isActive
                        ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                        : 'text-slate-300 hover:bg-slate-800/70 hover:text-white border border-transparent'
                    }`}
                  >
                    {item.label}
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}
