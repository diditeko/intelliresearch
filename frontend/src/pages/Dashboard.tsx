import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { researchApi, agentsApi, healthApi } from '@/services/api'
import { Badge, Skeleton } from '@/components/common/Loading'
import { Button } from '@/components/common/Button'
import { DataTable } from '@/components/visualizations/DataTable'
import { formatDate, timeAgo, statusColor, agentDisplayName } from '@/utils/helpers'
import {
  CheckCircle2, XCircle, Loader2, FileText, Bot, Activity,
  TrendingUp, ArrowRight,
} from 'lucide-react'
import type { SessionStatus } from '@/types'
import { cn } from '@/utils/helpers'

function StatCard({ label, value, icon: Icon, trend }: {
  label: string
  value: string | number
  icon: React.ElementType
  trend?: string
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-muted-foreground">{label}</span>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </div>
      <div className="text-2xl font-semibold">{value}</div>
      {trend && <div className="text-xs text-muted-foreground mt-1">{trend}</div>}
    </div>
  )
}

export function Dashboard() {
  const navigate = useNavigate()

  const { data: sessions } = useQuery({
    queryKey: ['sessions'],
    queryFn: () => researchApi.listSessions({ page_size: 50 }),
    refetchInterval: 10_000,
  })

  const { data: agents } = useQuery({
    queryKey: ['agents'],
    queryFn: agentsApi.list,
    refetchInterval: 10_000,
  })

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: healthApi.full,
    refetchInterval: 30_000,
  })

  const total = sessions?.total ?? 0
  const completed = sessions?.items.filter((s) => s.status === 'completed').length ?? 0
  const running = sessions?.items.filter((s) => s.status === 'running').length ?? 0
  const failed = sessions?.items.filter((s) => s.status === 'failed').length ?? 0

  const recentRows = (sessions?.items ?? []).slice(0, 8).map((s) => [
    s.query.slice(0, 50) + (s.query.length > 50 ? '…' : ''),
    s.status,
    timeAgo(s.created_at),
    s.output_format,
  ])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Dashboard</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Overview of your IntelliResearch platform
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Total Sessions" value={total} icon={FileText} />
        <StatCard label="Completed" value={completed} icon={CheckCircle2} trend="All time" />
        <StatCard label="Running" value={running} icon={Loader2} />
        <StatCard label="Failed" value={failed} icon={XCircle} />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Recent sessions */}
        <div className="lg:col-span-2 rounded-lg border border-border bg-card">
          <div className="flex items-center justify-between px-4 py-3 border-b border-border">
            <span className="text-sm font-medium">Recent Sessions</span>
            <Button variant="ghost" size="sm" onClick={() => navigate('/reports')} className="gap-1 text-xs">
              View all <ArrowRight className="h-3 w-3" />
            </Button>
          </div>
          <DataTable
            headers={['Query', 'Status', 'Created', 'Format']}
            rows={recentRows}
            className="border-0 rounded-none"
          />
        </div>

        {/* Agent status */}
        <div className="rounded-lg border border-border bg-card">
          <div className="flex items-center gap-2 px-4 py-3 border-b border-border">
            <Bot className="h-4 w-4 text-muted-foreground" />
            <span className="text-sm font-medium">Agents</span>
          </div>
          <div className="p-3 space-y-2">
            {agents?.map((agent) => (
              <div key={agent.role} className="flex items-center justify-between rounded-md px-2 py-1.5">
                <span className="text-xs text-muted-foreground">{agentDisplayName(agent.role)}</span>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-muted-foreground">{agent.success_rate}</span>
                  <span className={cn('text-xs font-medium', statusColor(agent.status))}>
                    {agent.status}
                  </span>
                </div>
              </div>
            ))}
            {!agents && Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-8 w-full" />
            ))}
          </div>
        </div>
      </div>

      {/* System health */}
      {health && (
        <div className="rounded-lg border border-border bg-card p-4">
          <div className="flex items-center gap-2 mb-3">
            <Activity className="h-4 w-4 text-muted-foreground" />
            <span className="text-sm font-medium">System Health</span>
          </div>
          <div className="flex flex-wrap gap-3">
            {health.components.map((c) => (
              <div key={c.name} className="flex items-center gap-2 text-xs">
                <span className={cn('h-2 w-2 rounded-full', {
                  'bg-green-500': c.status === 'healthy',
                  'bg-yellow-500': c.status === 'degraded',
                  'bg-red-500': c.status === 'unhealthy',
                  'bg-muted-foreground': c.status === 'unknown',
                })} />
                <span className="text-muted-foreground">{c.name}</span>
                <span className={statusColor(c.status)}>{c.status}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
