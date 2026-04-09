// @ts-nocheck
import { CheckCircle2, Circle, Loader2, XCircle, Clock } from 'lucide-react'
import { useAppSelector } from '@/store/store'
import { agentDisplayName, agentOrder } from '@/utils/helpers'
import type { AgentRole, AgentStatus } from '@/types'
import { cn } from '@/utils/helpers'

const AGENTS: AgentRole[] = ['research', 'analyst', 'fact_checker', 'visualizer', 'writer']

function AgentIcon({ status }: { status: AgentStatus }) {
  switch (status) {
    case 'completed':
      return <CheckCircle2 className="h-5 w-5 text-green-400 shrink-0" />
    case 'thinking':
    case 'acting':
      return <Loader2 className="h-5 w-5 text-blue-400 shrink-0 animate-spin" />
    case 'failed':
      return <XCircle className="h-5 w-5 text-red-400 shrink-0" />
    default:
      return <Circle className="h-5 w-5 text-muted-foreground/30 shrink-0" />
  }
}

function statusLabel(status: AgentStatus): string {
  switch (status) {
    case 'thinking': return 'Thinking…'
    case 'acting': return 'Working…'
    case 'completed': return 'Done'
    case 'failed': return 'Failed'
    default: return 'Waiting'
  }
}

export function AgentProgress() {
  const { agentProgress, isRunning, activeSession } = useAppSelector((s) => s.research)

  if (!isRunning && !activeSession) return null

  const sorted = [...AGENTS].sort((a, b) => agentOrder(a) - agentOrder(b))

  return (
    <div className="rounded-lg border border-border bg-card p-4 space-y-1">
      <div className="flex items-center gap-2 mb-3">
        {isRunning && <Loader2 className="h-4 w-4 animate-spin text-primary" />}
        {!isRunning && activeSession?.status === 'completed' && (
          <CheckCircle2 className="h-4 w-4 text-green-400" />
        )}
        {!isRunning && activeSession?.status === 'failed' && (
          <XCircle className="h-4 w-4 text-red-400" />
        )}
        <span className="text-sm font-medium">
          {isRunning ? 'Running pipeline…' : activeSession?.status === 'completed' ? 'Pipeline complete' : 'Pipeline failed'}
        </span>
      </div>

      <div className="space-y-2">
        {sorted.map((role, idx) => {
          const prog = agentProgress[role]
          const isActive = prog.status === 'thinking' || prog.status === 'acting'

          return (
            <div key={role} className="flex items-start gap-3">
              {/* connector line */}
              <div className="flex flex-col items-center">
                <AgentIcon status={prog.status} />
                {idx < sorted.length - 1 && (
                  <div className={cn('w-px flex-1 my-1', prog.status === 'completed' ? 'bg-green-400/30' : 'bg-border')} style={{ minHeight: 12 }} />
                )}
              </div>

              <div className="flex-1 pb-2 min-w-0">
                <div className="flex items-center justify-between gap-2">
                  <span className={cn('text-sm', isActive ? 'text-foreground' : 'text-muted-foreground')}>
                    {agentDisplayName(role)}
                  </span>
                  <span className={cn('text-xs shrink-0', {
                    'text-green-400': prog.status === 'completed',
                    'text-blue-400': isActive,
                    'text-red-400': prog.status === 'failed',
                    'text-muted-foreground': prog.status === 'idle',
                  })}>
                    {statusLabel(prog.status)}
                  </span>
                </div>
                {prog.message && isActive && (
                  <p className="text-xs text-muted-foreground mt-0.5 truncate">{prog.message}</p>
                )}
              </div>
            </div>
          )
        })}
      </div>

      {isRunning && (
        <p className="text-xs text-muted-foreground pt-2 border-t border-border">
          <Clock className="inline h-3 w-3 mr-1" />
          Research typically takes 1–3 minutes
        </p>
      )}
    </div>
  )
}
