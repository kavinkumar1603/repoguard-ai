import type { PageId } from '../types/navigation'

interface NavItem {
  id: PageId
  label: string
  icon: string
}

interface NavGroup {
  title: string
  items: NavItem[]
}

const NAV_GROUPS: NavGroup[] = [
  {
    title: 'Platform',
    items: [
      {
        id: 'overview',
        label: 'Overview Dashboard',
        icon: 'M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z',
      },
    ],
  },
  {
    title: 'Repository & Intelligence',
    items: [
      {
        id: 'repositories',
        label: 'Repository Management',
        icon: 'M4 6a2 2 0 012-2h4l2 2h6a2 2 0 012 2v8a2 2 0 01-2 2H6a2 2 0 01-2-2V6z',
      },
      {
        id: 'analysis',
        label: 'Repository Analysis',
        icon: 'M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z',
      },
    ],
  },
  {
    title: 'Task & Benchmark Authoring',
    items: [
      {
        id: 'task-generation',
        label: 'Feature Task Generation',
        icon: 'M13 10V3L4 14h7v7l9-11h-7z',
      },
      {
        id: 'task-details',
        label: 'Task Details',
        icon: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2',
      },
      {
        id: 'reference-review',
        label: 'Reference Implementation',
        icon: 'M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4',
      },
      {
        id: 'test-results',
        label: 'Test Execution Results',
        icon: 'M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z',
      },
      {
        id: 'package-export',
        label: 'Benchmark Package Export',
        icon: 'M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4',
      },
    ],
  },
  {
    title: 'Agent Benchmarking & Scoring',
    items: [
      {
        id: 'agent-config',
        label: 'AI Agent Configuration',
        icon: 'M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4',
      },
      {
        id: 'agent-comparison',
        label: 'Agent Comparison',
        icon: 'M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z',
      },
      {
        id: 'security-analysis',
        label: 'Security Analysis',
        icon: 'M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z',
      },
      {
        id: 'evaluation-reports',
        label: 'Evaluation Reports',
        icon: 'M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z',
      },
    ],
  },
]

interface SidebarNavProps {
  activePage: PageId
  onSelectPage: (page: PageId) => void
}

export function SidebarNav({ activePage, onSelectPage }: SidebarNavProps) {
  return (
    <nav className="space-y-6" aria-label="Primary Navigation">
      {NAV_GROUPS.map((group) => (
        <div key={group.title} className="space-y-1">
          <h2 className="px-2.5 text-[10px] font-semibold uppercase tracking-widest text-zinc-500">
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
                    className={`group flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-[13px] font-medium transition-colors ${
                      isActive
                        ? 'bg-indigo-500/15 text-indigo-300 shadow-[inset_0_0_0_1px_rgba(99,102,241,0.28)]'
                        : 'text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-100'
                    }`}
                  >
                    <svg
                      className={`h-4 w-4 shrink-0 transition-colors ${
                        isActive
                          ? 'text-indigo-400'
                          : 'text-zinc-500 group-hover:text-zinc-300'
                      }`}
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        d={item.icon}
                      />
                    </svg>
                    <span className="truncate">{item.label}</span>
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
