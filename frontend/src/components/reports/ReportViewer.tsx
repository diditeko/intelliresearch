import ReactMarkdown from 'react-markdown'
import { useQuery } from '@tanstack/react-query'
import { researchApi } from '@/services/api'
import { ResultsViewer } from '@/components/research/ResultsViewer'
import { ExportButton } from './ExportButton'
import { PageLoader, Skeleton } from '@/components/common/Loading'
import { formatDate, formatDuration } from '@/utils/helpers'
import { Calendar, Timer, BookOpen } from 'lucide-react'

interface Props {
  sessionId: string
}

export function ReportViewer({ sessionId }: Props) {
  const { data: session, isLoading } = useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => researchApi.getSession(sessionId),
    refetchInterval: (q) =>
      q.state.data?.status === 'running' ? 3000 : false,
  })

  if (isLoading) return <PageLoader />
  if (!session) return <p className="text-muted-foreground p-4">Session not found.</p>

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="rounded-lg border border-border bg-card p-4">
        <h2 className="text-base font-semibold leading-snug mb-3">{session.query}</h2>
        <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
          <span className="flex items-center gap-1">
            <Calendar className="h-3.5 w-3.5" />
            {formatDate(session.created_at)}
          </span>
          <span className="flex items-center gap-1">
            <Timer className="h-3.5 w-3.5" />
            {formatDuration(session.created_at, session.completed_at)}
          </span>
          {session.report && (
            <span className="flex items-center gap-1">
              <BookOpen className="h-3.5 w-3.5" />
              {session.report.word_count.toLocaleString()} words
            </span>
          )}
          <ExportButton sessionId={sessionId} />
        </div>
      </div>

      {session.status === 'running' && (
        <div className="rounded-lg border border-blue-500/20 bg-blue-500/5 p-4 text-sm text-blue-400">
          Research is still running… This page will update automatically.
        </div>
      )}

      {session.status === 'failed' && (
        <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-400">
          This session failed. You can retry it from the session list.
        </div>
      )}

      {session.status === 'completed' && <ResultsViewer session={session} />}
    </div>
  )
}
