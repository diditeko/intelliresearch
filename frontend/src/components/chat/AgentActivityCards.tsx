import { CheckCircle, Circle, Loader2, XCircle } from 'lucide-react'
import { clsx } from 'clsx'
import type { AgentCard } from '../../types/chat'

interface Props { agents: AgentCard[] }

const statusIcon = (status: AgentCard['status']) => {
  switch (status) {
    case 'done':    return <CheckCircle className="w-4 h-4 text-green-500" />
    case 'running': return <Loader2    className="w-4 h-4 text-blue-500 animate-spin" />
    case 'failed':  return <XCircle    className="w-4 h-4 text-red-500" />
    default:        return <Circle     className="w-4 h-4 text-zinc-400" />
  }
}

export function AgentActivityCards({ agents }: Props) {
  return (
    <div className="flex flex-col gap-1.5 my-2">
      {agents.map(agent => (
        <div
          key={agent.name}
          className={clsx(
            'flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-all',
            agent.status === 'running' && 'bg-blue-500/10 border border-blue-500/20',
            agent.status === 'done'    && 'bg-green-500/8 border border-green-500/15',
            agent.status === 'failed'  && 'bg-red-500/10 border border-red-500/20',
            agent.status === 'waiting' && 'bg-zinc-500/5 border border-zinc-700/30',
          )}
        >
          {statusIcon(agent.status)}
          <span className="text-base leading-none">{agent.emoji}</span>
          <span className={clsx(
            'font-medium',
            agent.status === 'running' && 'text-blue-400',
            agent.status === 'done'    && 'text-green-400',
            agent.status === 'failed'  && 'text-red-400',
            agent.status === 'waiting' && 'text-zinc-500',
          )}>
            {agent.label}
          </span>
          {agent.status === 'running' && (
            <span className="ml-auto text-xs text-blue-400 animate-pulse">in progress</span>
          )}
          {agent.status === 'done' && (
            <span className="ml-auto text-xs text-green-500">done</span>
          )}
          {agent.error && (
            <span className="ml-auto text-xs text-red-400 truncate max-w-[200px]">{agent.error}</span>
          )}
        </div>
      ))}
    </div>
  )
}
