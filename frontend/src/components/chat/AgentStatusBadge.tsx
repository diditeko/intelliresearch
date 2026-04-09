import { useState, useRef, useEffect } from 'react'
import { Bot, CheckCircle2, XCircle, Activity, Cpu } from 'lucide-react'
import { clsx } from 'clsx'
import { useAppSelector } from '../../store/store'
import { useTheme } from '../../contexts/ThemeContext'

const AGENT_META: Record<string, { label: string; emoji: string }> = {
  research:     { label: 'Research',     emoji: '🔍' },
  analyst:      { label: 'Analyst',      emoji: '📊' },
  fact_checker: { label: 'Fact-checker', emoji: '✅' },
  visualizer:   { label: 'Visualizer',   emoji: '📈' },
  writer:       { label: 'Writer',       emoji: '✍️' },
}

export function AgentStatusBadge() {
  const [open, setOpen] = useState(false)
  const panelRef = useRef<HTMLDivElement>(null)
  const { theme } = useTheme()
  const dark = theme === 'dark'
  const stats = useAppSelector(s => s.chat.agentStats)

  const isActive = stats.activeAgents.length > 0
  const totalAgentRuns = Object.values(stats.perAgent).reduce((s, r) => s + r.runs, 0)

  // close on outside click
  useEffect(() => {
    if (!open) return
    const handler = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [open])

  return (
    <div className="relative" ref={panelRef}>
      {/* ── Trigger button ── */}
      <button
        onClick={() => setOpen(o => !o)}
        className={clsx(
          'relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs transition-colors',
          open
            ? 'bg-purple-500/20 text-purple-400'
            : dark
              ? 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-200'
              : 'text-slate-500 hover:bg-slate-100 hover:text-slate-700',
        )}
        title="Agent status"
      >
        <div className="relative">
          <Bot className={clsx('w-4 h-4', isActive && 'text-green-400')} />
          {isActive && (
            <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-green-400 animate-pulse" />
          )}
        </div>
        <span className="hidden sm:inline">Agents</span>
        {isActive && (
          <span className="bg-green-500 text-white text-[10px] font-bold rounded-full px-1.5 py-0.5 leading-none">
            {stats.activeAgents.length}
          </span>
        )}
      </button>

      {/* ── Popup panel ── */}
      {open && (
        <div className={clsx(
          'absolute right-0 top-full mt-2 w-72 rounded-2xl shadow-xl border z-50',
          'overflow-hidden',
          dark ? 'bg-zinc-900 border-zinc-700' : 'bg-white border-slate-200',
        )}>
          {/* Header */}
          <div className={clsx(
            'flex items-center gap-2 px-4 py-3 border-b',
            dark ? 'border-zinc-800 bg-zinc-800/60' : 'border-slate-100 bg-slate-50',
          )}>
            <div className={clsx(
              'w-7 h-7 rounded-lg flex items-center justify-center',
              isActive ? 'bg-green-500/20' : dark ? 'bg-zinc-700' : 'bg-slate-100',
            )}>
              <Bot className={clsx('w-4 h-4', isActive ? 'text-green-400' : dark ? 'text-zinc-400' : 'text-slate-500')} />
            </div>
            <div>
              <p className={clsx('text-xs font-semibold', dark ? 'text-zinc-100' : 'text-slate-800')}>
                Agent System
              </p>
              <p className={clsx('text-[10px]', isActive ? 'text-green-400' : dark ? 'text-zinc-500' : 'text-slate-400')}>
                {isActive ? `${stats.activeAgents.length} agent${stats.activeAgents.length > 1 ? 's' : ''} running` : 'All agents idle'}
              </p>
            </div>
            {isActive && <span className="ml-auto w-2 h-2 rounded-full bg-green-400 animate-pulse" />}
          </div>

          {/* ── Session stats ── */}
          <div className={clsx('px-4 py-3 grid grid-cols-3 gap-2 border-b', dark ? 'border-zinc-800' : 'border-slate-100')}>
            <StatCell
              icon={<Activity className="w-3.5 h-3.5 text-blue-400" />}
              label="Queries"
              value={stats.totalQueries}
              dark={dark}
            />
            <StatCell
              icon={<CheckCircle2 className="w-3.5 h-3.5 text-green-400" />}
              label="Success"
              value={stats.successCount}
              dark={dark}
            />
            <StatCell
              icon={<XCircle className="w-3.5 h-3.5 text-red-400" />}
              label="Failed"
              value={stats.failedCount}
              dark={dark}
            />
          </div>

          {/* ── Currently running ── */}
          {isActive && (
            <div className={clsx('px-4 py-2.5 border-b', dark ? 'border-zinc-800' : 'border-slate-100')}>
              <p className={clsx('text-[10px] font-semibold uppercase tracking-wide mb-2', dark ? 'text-zinc-500' : 'text-slate-400')}>
                Running now
              </p>
              <div className="flex flex-wrap gap-1.5">
                {stats.activeAgents.map(name => (
                  <span key={name} className="flex items-center gap-1 text-[11px] bg-green-500/15 text-green-400 rounded-full px-2 py-0.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
                    {AGENT_META[name]?.emoji} {AGENT_META[name]?.label ?? name}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* ── Per-agent stats ── */}
          {totalAgentRuns > 0 ? (
            <div className="px-4 py-3">
              <p className={clsx('text-[10px] font-semibold uppercase tracking-wide mb-2', dark ? 'text-zinc-500' : 'text-slate-400')}>
                Agent history
              </p>
              <div className="space-y-1.5">
                {Object.entries(stats.perAgent).map(([name, rec]) => (
                  <AgentRow key={name} name={name} rec={rec} dark={dark} />
                ))}
              </div>
            </div>
          ) : (
            <div className="px-4 py-4 text-center">
              <Cpu className={clsx('w-6 h-6 mx-auto mb-1', dark ? 'text-zinc-600' : 'text-slate-300')} />
              <p className={clsx('text-xs', dark ? 'text-zinc-600' : 'text-slate-400')}>
                No agent activity yet
              </p>
              <p className={clsx('text-[10px] mt-0.5', dark ? 'text-zinc-700' : 'text-slate-300')}>
                Send a research query to activate agents
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── helpers ──────────────────────────────────────────────────────────────────

function StatCell({ icon, label, value, dark }: {
  icon: React.ReactNode; label: string; value: number; dark: boolean
}) {
  return (
    <div className={clsx('rounded-xl px-2 py-2 flex flex-col items-center gap-0.5', dark ? 'bg-zinc-800/60' : 'bg-slate-50')}>
      {icon}
      <span className={clsx('text-sm font-bold', dark ? 'text-zinc-100' : 'text-slate-800')}>{value}</span>
      <span className={clsx('text-[10px]', dark ? 'text-zinc-500' : 'text-slate-400')}>{label}</span>
    </div>
  )
}

function AgentRow({ name, rec, dark }: {
  name: string; rec: { runs: number; success: number; failed: number }; dark: boolean
}) {
  const meta = AGENT_META[name] ?? { label: name, emoji: '🤖' }
  const pct = rec.runs > 0 ? Math.round((rec.success / rec.runs) * 100) : 0

  return (
    <div className="flex items-center gap-2">
      <span className="text-sm w-5 text-center">{meta.emoji}</span>
      <span className={clsx('text-xs flex-1 truncate', dark ? 'text-zinc-300' : 'text-slate-600')}>{meta.label}</span>
      <div className="flex items-center gap-1.5 text-[10px]">
        <span className={clsx(dark ? 'text-zinc-500' : 'text-slate-400')}>{rec.runs}x</span>
        <span className="text-green-400">{rec.success}✓</span>
        {rec.failed > 0 && <span className="text-red-400">{rec.failed}✗</span>}
        <span className={clsx('font-medium', pct === 100 ? 'text-green-400' : pct >= 80 ? 'text-yellow-400' : 'text-red-400')}>
          {pct}%
        </span>
      </div>
    </div>
  )
}
