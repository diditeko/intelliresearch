import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import {
  BookOpen, BarChart3, ShieldCheck, FileText, ChevronDown, ChevronUp,
  ExternalLink, TrendingUp, Lightbulb, AlertTriangle, CheckCircle2,
} from 'lucide-react'
import { Badge } from '@/components/common/Loading'
import { Button } from '@/components/common/Button'
import { verdictColor, confidenceLabel, formatDate, truncate } from '@/utils/helpers'
import type { ResearchSession } from '@/types'
import { cn } from '@/utils/helpers'

interface Props {
  session: ResearchSession
}

function Section({ title, icon: Icon, children, defaultOpen = true }: {
  title: string
  icon: React.ElementType
  children: React.ReactNode
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="rounded-lg border border-border overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between px-4 py-3 bg-card hover:bg-accent transition-colors"
      >
        <div className="flex items-center gap-2">
          <Icon className="h-4 w-4 text-primary" />
          <span className="text-sm font-medium">{title}</span>
        </div>
        {open ? <ChevronUp className="h-4 w-4 text-muted-foreground" /> : <ChevronDown className="h-4 w-4 text-muted-foreground" />}
      </button>
      {open && <div className="p-4 bg-background/50">{children}</div>}
    </div>
  )
}

export function ResultsViewer({ session }: Props) {
  const { research_result, analysis_result, fact_check_result, report } = session

  return (
    <div className="space-y-3">
      {/* Research */}
      {research_result && (
        <Section title="Research Results" icon={BookOpen}>
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Confidence:</span>
              <Badge variant={research_result.confidence_score >= 0.7 ? 'success' : 'warning'}>
                {confidenceLabel(research_result.confidence_score)} ({(research_result.confidence_score * 100).toFixed(0)}%)
              </Badge>
              <span className="text-xs text-muted-foreground ml-2">
                {research_result.sources.length} sources
              </span>
            </div>

            <p className="text-sm text-muted-foreground leading-relaxed">
              {research_result.synthesis}
            </p>

            {research_result.key_finding.length > 0 && (
              <div>
                <p className="text-xs font-medium text-muted-foreground mb-2">Key Findings</p>
                <ul className="space-y-1">
                  {research_result.key_finding.map((f, i) => (
                    <li key={i} className="flex items-start gap-2 text-sm">
                      <span className="text-primary mt-0.5">•</span>
                      {f}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {research_result.sources.length > 0 && (
              <details className="group">
                <summary className="cursor-pointer text-xs text-muted-foreground hover:text-foreground">
                  Show {research_result.sources.length} sources
                </summary>
                <div className="mt-2 space-y-2">
                  {research_result.sources.map((s, i) => (
                    <div key={i} className="rounded border border-border p-2 text-xs space-y-1">
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-medium truncate">{s.title || 'Untitled'}</span>
                        <Badge variant={s.source_type === 'web' ? 'secondary' : 'default'}>
                          {s.source_type}
                        </Badge>
                      </div>
                      {s.url && (
                        <a
                          href={s.url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center gap-1 text-primary hover:underline truncate"
                        >
                          <ExternalLink className="h-3 w-3 shrink-0" />
                          {s.url}
                        </a>
                      )}
                      <p className="text-muted-foreground line-clamp-2">{truncate(s.content, 200)}</p>
                    </div>
                  ))}
                </div>
              </details>
            )}
          </div>
        </Section>
      )}

      {/* Analysis */}
      {analysis_result && (
        <Section title="Analysis" icon={TrendingUp}>
          <div className="space-y-3">
            <Badge variant="secondary">{analysis_result.analysis_type.replace('_', ' ')}</Badge>

            {analysis_result.insights.length > 0 && (
              <div>
                <div className="flex items-center gap-1.5 mb-2">
                  <Lightbulb className="h-3.5 w-3.5 text-yellow-400" />
                  <p className="text-xs font-medium text-muted-foreground">Insights</p>
                </div>
                <ul className="space-y-1">
                  {analysis_result.insights.map((ins, i) => (
                    <li key={i} className="text-sm flex items-start gap-2">
                      <span className="text-yellow-400 mt-0.5">•</span>
                      {ins}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {analysis_result.recommendations.length > 0 && (
              <div>
                <p className="text-xs font-medium text-muted-foreground mb-2">Recommendations</p>
                <ul className="space-y-1">
                  {analysis_result.recommendations.map((r, i) => (
                    <li key={i} className="text-sm flex items-start gap-2">
                      <span className="text-primary mt-0.5">→</span>
                      {r}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </Section>
      )}

      {/* Fact Check */}
      {fact_check_result && (
        <Section title="Fact Check" icon={ShieldCheck}>
          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1.5">
                {fact_check_result.verdict === 'pass' ? (
                  <CheckCircle2 className="h-4 w-4 text-green-400" />
                ) : (
                  <AlertTriangle className="h-4 w-4 text-red-400" />
                )}
                <span className={cn('text-sm font-medium', fact_check_result.verdict === 'pass' ? 'text-green-400' : 'text-red-400')}>
                  {fact_check_result.verdict.toUpperCase()}
                </span>
              </div>
              <span className="text-xs text-muted-foreground">
                Accuracy: {(fact_check_result.overall_accuracy * 100).toFixed(0)}% · {fact_check_result.metadata.total_claims} claims checked
              </span>
            </div>

            <p className="text-sm text-muted-foreground">{fact_check_result.assessment}</p>

            {fact_check_result.claims.length > 0 && (
              <details>
                <summary className="cursor-pointer text-xs text-muted-foreground hover:text-foreground">
                  Show all {fact_check_result.claims.length} claims
                </summary>
                <div className="mt-2 space-y-2">
                  {fact_check_result.claims.map((c, i) => (
                    <div key={i} className="rounded border border-border p-2 text-xs space-y-1">
                      <div className="flex items-start justify-between gap-2">
                        <span className="text-muted-foreground line-clamp-2">{c.claim}</span>
                        <span className={cn('shrink-0 font-medium', verdictColor(c.verdict))}>
                          {c.verdict.replace('_', ' ')}
                        </span>
                      </div>
                      <p className="text-muted-foreground/70">{c.explanation}</p>
                    </div>
                  ))}
                </div>
              </details>
            )}
          </div>
        </Section>
      )}

      {/* Report */}
      {report && (
        <Section title="Full Report" icon={FileText}>
          <div className="prose prose-sm prose-invert max-w-none">
            <ReactMarkdown>{report.full_report}</ReactMarkdown>
          </div>
        </Section>
      )}
    </div>
  )
}
