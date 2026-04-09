// @ts-nocheck
import { useAppSelector } from '@/store/store'
import { ResearchForm } from '@/components/research/ResearchForm'
import { AgentProgress } from '@/components/research/AgentProgress'
import { ResultsViewer } from '@/components/research/ResultsViewer'
import { useWebSocket } from '@/hooks/useWebSocket'

export function Research() {
  const { activeSession, isRunning } = useAppSelector((s) => s.research)
  useWebSocket(activeSession?.id ?? null)

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-xl font-semibold">Research</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Run the full 5-agent research pipeline on any question.
        </p>
      </div>

      {/* Form */}
      <div className="rounded-lg border border-border bg-card p-4">
        <ResearchForm />
      </div>

      {/* Agent progress */}
      {(isRunning || activeSession) && <AgentProgress />}

      {/* Results */}
      {activeSession && activeSession.status === 'completed' && (
        <ResultsViewer session={activeSession} />
      )}
    </div>
  )
}
