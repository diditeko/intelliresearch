import { useEffect, useState, useMemo } from 'react'
import { Check, Loader2, X, Clock } from 'lucide-react'
import { clsx } from 'clsx'
import type { AgentCard, AgentName } from '../../types/chat'

interface Props { agents: AgentCard[] }

/**
 * Agents that may run in parallel after the research step.
 * They render side-by-side to make the parallelism visible to the user.
 */
const PARALLEL_GROUP: AgentName[] = ['analyst', 'fact_checker']

/**
 * Premium agent timeline.
 *
 * - Renders a vertical timeline with a connector line.
 * - Groups parallel agents (analyst + fact_checker) into a single row.
 * - Shows live elapsed seconds while running.
 * - Uses tokenized surface styles, no hardcoded zinc/slate.
 */
export function AgentActivityCards({ agents }: Props) {
  // Tick every second so the running duration label updates live.
  const [tick, setTick] = useState(0)
  useEffect(() => {
    const hasRunning = agents.some(a => a.status === 'running')
    if (!hasRunning) return
    const id = setInterval(() => setTick(t => t + 1), 1000)
    return () => clearInterval(id)
  }, [agents])

  // Group parallel agents into rows. Each "row" is one or more agents that
  // render horizontally.
  const rows = useMemo<AgentCard[][]>(() => {
    const result: AgentCard[][] = []
    const parallel = agents.filter(a => PARALLEL_GROUP.includes(a.name))
    const sequential = agents.filter(a => !PARALLEL_GROUP.includes(a.name))

    // research first if present
    const research = sequential.find(a => a.name === 'research')
    if (research) result.push([research])

    if (parallel.length) result.push(parallel)

    // remaining sequential after research, in display order
    const ORDER: AgentName[] = ['visualizer', 'writer']
    for (const name of ORDER) {
      const agent = sequential.find(a => a.name === name)
      if (agent) result.push([agent])
    }

    return result
  }, [agents])

  return (
    <div className="my-3 relative" aria-label="Agent activity timeline">
      {/* Vertical connector line */}
      <div
        aria-hidden
        className="absolute left-[15px] top-3 bottom-3 w-px"
        style={{ background: 'linear-gradient(to bottom, var(--border-strong), transparent)' }}
      />

      <div className="flex flex-col gap-2.5">
        {rows.map((row, idx) => (
          <div
            key={idx}
            className="flex gap-2.5 animate-fade-in-up"
            style={{ animationDelay: `${idx * 60}ms` }}
          >
            {row.map(agent => (
              <AgentTimelineItem key={agent.name} agent={agent} tick={tick} />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────

interface ItemProps {
  agent: AgentCard
  tick: number
}

function AgentTimelineItem({ agent, tick: _tick }: ItemProps) {
  const elapsed = useElapsed(agent)

  return (
    <div
      className={clsx(
        'flex-1 min-w-0 flex items-center gap-3 px-3.5 py-2.5 rounded-xl border transition-all duration-200',
        'relative',
        agent.status === 'running'
          && 'border-[color:var(--accent-soft)] bg-[color:var(--accent-soft)]',
        agent.status === 'done'
          && 'border-[color:var(--success-soft)] bg-[color:var(--success-soft)]',
        agent.status === 'failed'
          && 'border-[color:var(--danger-soft)] bg-[color:var(--danger-soft)]',
        agent.status === 'waiting'
          && 'border-th bg-card-th opacity-70',
      )}
    >
      {/* Status indicator (z-indexed above timeline line) */}
      <div className="relative z-10 shrink-0">
        <StatusIndicator status={agent.status} />
      </div>

      {/* Label + emoji */}
      <div className="flex-1 min-w-0 flex items-center gap-2">
        <span className="text-base leading-none" aria-hidden>
          {agent.emoji}
        </span>
        <span
          className={clsx(
            'truncate text-sm font-medium',
            agent.status === 'running' && 'text-accent-th',
            agent.status === 'done' && 'text-primary-th',
            agent.status === 'failed' && 'text-[color:var(--danger)]',
            agent.status === 'waiting' && 'text-muted-th',
          )}
        >
          {agent.label}
        </span>
      </div>

      {/* Right-side meta */}
      <div className="shrink-0 text-xs flex items-center gap-1.5">
        {agent.status === 'running' && elapsed != null && (
          <span className="flex items-center gap-1 text-accent-th tabular-nums">
            <Clock className="w-3 h-3" />
            {elapsed}s
          </span>
        )}
        {agent.status === 'done' && elapsed != null && (
          <span className="text-muted-th tabular-nums">{elapsed}s</span>
        )}
        {agent.error && (
          <span className="text-[color:var(--danger)] truncate max-w-[140px]">
            {agent.error}
          </span>
        )}
      </div>
    </div>
  )
}

function StatusIndicator({ status }: { status: AgentCard['status'] }) {
  const base =
    'w-7 h-7 rounded-full flex items-center justify-center border transition-colors'

  switch (status) {
    case 'done':
      return (
        <div
          className={clsx(base, 'border-[color:var(--success)] bg-[color:var(--success-soft)]')}
        >
          <Check className="w-3.5 h-3.5 text-[color:var(--success)]" strokeWidth={3} />
        </div>
      )
    case 'running':
      return (
        <div
          className={clsx(
            base,
            'border-[color:var(--accent)] bg-[color:var(--accent-soft)] animate-pulse-ring',
          )}
        >
          <Loader2 className="w-3.5 h-3.5 text-[color:var(--accent)] animate-spin" />
        </div>
      )
    case 'failed':
      return (
        <div className={clsx(base, 'border-[color:var(--danger)] bg-[color:var(--danger-soft)]')}>
          <X className="w-3.5 h-3.5 text-[color:var(--danger)]" strokeWidth={3} />
        </div>
      )
    default:
      return (
        <div className={clsx(base, 'border-th bg-app')}>
          <div className="w-1.5 h-1.5 rounded-full bg-[color:var(--text-faint)]" />
        </div>
      )
  }
}

/** Returns elapsed seconds for an agent based on startedAt/completedAt timestamps. */
function useElapsed(agent: AgentCard): number | null {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    if (agent.status !== 'running') return
    const id = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(id)
  }, [agent.status])

  if (!agent.startedAt) return null
  const end = agent.completedAt ?? now
  return Math.max(0, Math.round((end - agent.startedAt) / 1000))
}
