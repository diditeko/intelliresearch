import { useQuery } from '@tanstack/react-query'
import { agentsApi } from '@/services/api'
import { Badge, CardSkeleton } from '@/components/common/Loading'
import { agentDisplayName, statusColor } from '@/utils/helpers'
import { Bot, CheckCircle2, Activity } from 'lucide-react'
import { cn } from '@/utils/helpers'

const AGENT_DESCRIPTIONS: Record<string, string> = {
  research: 'Gathers information from web search (Tavily) and the local knowledge base (RAG). Synthesizes findings and scores source credibility.',
  analyst: 'Performs deep analysis on research results. Identifies patterns, trends, and generates actionable insights and strategic recommendations.',
  fact_checker: 'Extracts verifiable claims from the research synthesis and validates each one against sources and the knowledge base.',
  visualizer: 'Extracts chartable datasets from analysis output and creates interactive visualizations using Recharts / Plotly.',
  writer: 'Assembles all agent outputs into a structured professional report with executive summary, sections, and conclusion.',
}

export function Agents() {
  const { data: agents, isLoading } = useQuery({
    queryKey: ['agents'],
    queryFn: agentsApi.list,
    refetchInterval: 5000,
  })

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-xl font-semibold">Agents</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Status and metrics for all 5 specialized agents.
        </p>
      </div>

      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => <CardSkeleton key={i} />)}
        </div>
      )}

      <div className="space-y-3">
        {agents?.map((agent) => (
          <div key={agent.role} className="rounded-lg border border-border bg-card p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="rounded-full bg-primary/10 p-2">
                  <Bot className="h-4 w-4 text-primary" />
                </div>
                <div>
                  <h3 className="text-sm font-medium">{agentDisplayName(agent.role)}</h3>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {AGENT_DESCRIPTIONS[agent.role]}
                  </p>
                </div>
              </div>
              <span className={cn('text-xs font-medium shrink-0', statusColor(agent.status))}>
                {agent.status}
              </span>
            </div>

            <div className="flex items-center gap-4 mt-3 pt-3 border-t border-border/50">
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <CheckCircle2 className="h-3.5 w-3.5 text-green-400" />
                <span>{agent.tasks_completed} tasks completed</span>
              </div>
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Activity className="h-3.5 w-3.5" />
                <span>Success rate: {agent.success_rate}</span>
              </div>
              {agent.current_task && (
                <div className="text-xs text-blue-400 truncate">
                  Current: {agent.current_task}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
