import { FileText, Clock, Hash, Trash2, RefreshCw } from 'lucide-react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { researchApi } from '@/services/api'
import { Badge } from '@/components/common/Loading'
import { Button } from '@/components/common/Button'
import { CardSkeleton } from '@/components/common/Loading'
import { formatDate, timeAgo, truncate } from '@/utils/helpers'
import type { SessionListItem, SessionStatus } from '@/types'
import { cn } from '@/utils/helpers'

const STATUS_BADGE: Record<SessionStatus, 'success' | 'secondary' | 'destructive'> = {
  completed: 'success',
  running: 'secondary',
  failed: 'destructive',
}

interface Props {
  onSelect: (id: string) => void
  selectedId?: string
}

export function ReportList({ onSelect, selectedId }: Props) {
  const queryClient = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['sessions'],
    queryFn: () => researchApi.listSessions({ page_size: 50 }),
    refetchInterval: 5000,
  })

  const deleteMut = useMutation({
    mutationFn: researchApi.deleteSession,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['sessions'] }),
  })

  const retryMut = useMutation({
    mutationFn: researchApi.retrySession,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['sessions'] }),
  })

  if (isLoading) {
    return (
      <div className="space-y-2 p-2">
        {Array.from({ length: 4 }).map((_, i) => <CardSkeleton key={i} />)}
      </div>
    )
  }

  if (!data?.items.length) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-center text-muted-foreground">
        <FileText className="h-10 w-10 mb-3 opacity-30" />
        <p className="text-sm">No sessions yet.</p>
        <p className="text-xs mt-1">Run a research query to get started.</p>
      </div>
    )
  }

  return (
    <div className="space-y-1 p-2">
      {data.items.map((item: SessionListItem) => (
        <div
          key={item.id}
          onClick={() => onSelect(item.id)}
          className={cn(
            'group rounded-lg border p-3 cursor-pointer transition-colors',
            selectedId === item.id
              ? 'border-primary/50 bg-primary/5'
              : 'border-border hover:bg-accent'
          )}
        >
          <div className="flex items-start justify-between gap-2">
            <p className="text-sm font-medium leading-snug line-clamp-2 flex-1">
              {truncate(item.query, 80)}
            </p>
            <Badge variant={STATUS_BADGE[item.status]}>{item.status}</Badge>
          </div>

          <div className="flex items-center justify-between mt-2">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Clock className="h-3 w-3" />
              <span title={formatDate(item.created_at)}>{timeAgo(item.created_at)}</span>
              <span className="text-border">·</span>
              <Hash className="h-3 w-3" />
              <span className="font-mono">{item.id.slice(0, 8)}</span>
            </div>

            <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
              {item.status === 'failed' && (
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-6 w-6"
                  title="Retry"
                  onClick={(e) => { e.stopPropagation(); retryMut.mutate(item.id) }}
                >
                  <RefreshCw className="h-3 w-3" />
                </Button>
              )}
              <Button
                variant="ghost"
                size="icon"
                className="h-6 w-6 text-destructive hover:text-destructive"
                title="Delete"
                onClick={(e) => { e.stopPropagation(); deleteMut.mutate(item.id) }}
              >
                <Trash2 className="h-3 w-3" />
              </Button>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
