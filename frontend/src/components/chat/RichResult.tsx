import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { ChevronDown, ChevronRight, ExternalLink, CheckCircle, AlertTriangle, XCircle } from 'lucide-react'
import { clsx } from 'clsx'
import type { ChatMessage } from '../../types/chat'

interface Props { message: ChatMessage }

function Section({ title, defaultOpen = false, children }: {
  title: string; defaultOpen?: boolean; children: React.ReactNode
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border border-zinc-700/50 rounded-lg overflow-hidden mb-2">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-2 px-4 py-2.5 bg-zinc-800/60 hover:bg-zinc-800 text-sm font-medium text-zinc-300 transition-colors text-left"
      >
        {open ? <ChevronDown className="w-4 h-4 shrink-0" /> : <ChevronRight className="w-4 h-4 shrink-0" />}
        {title}
      </button>
      {open && <div className="px-4 py-3 bg-zinc-900/40 text-sm text-zinc-300">{children}</div>}
    </div>
  )
}

function verdictIcon(v: string) {
  if (v === 'VERIFIED') return <CheckCircle className="w-3.5 h-3.5 text-green-500 shrink-0" />
  if (v === 'CONTRADICTED') return <XCircle className="w-3.5 h-3.5 text-red-500 shrink-0" />
  return <AlertTriangle className="w-3.5 h-3.5 text-yellow-500 shrink-0" />
}

export function RichResult({ message }: Props) {
  const { result, sources } = message
  if (!result) return null

  const { report, research, analysis, fact_check, cost_summary } = result
  const accuracy = fact_check?.overall_accuracy ?? null

  return (
    <div className="mt-3 space-y-1">

      {/* Full report */}
      {report?.full_report && (
        <Section title="📄 Full Report" defaultOpen>
          <div className="prose prose-invert prose-sm max-w-none">
            <ReactMarkdown>{report.full_report}</ReactMarkdown>
          </div>
        </Section>
      )}

      {/* Key findings */}
      {research?.key_finding?.length ? (
        <Section title="🔑 Key Findings">
          <ul className="space-y-1">
            {research.key_finding.map((f, i) => (
              <li key={i} className="flex gap-2">
                <span className="text-blue-400 shrink-0">•</span>
                <span>{f}</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {/* Analysis insights */}
      {analysis?.insights?.length ? (
        <Section title="📊 Insights">
          <div className="grid gap-1">
            {analysis.insights.map((ins, i) => (
              <div key={i} className="flex gap-2">
                <span className="text-purple-400 shrink-0">→</span>
                <span>{ins}</span>
              </div>
            ))}
          </div>
          {analysis.recommendations?.length ? (
            <div className="mt-3 pt-3 border-t border-zinc-700/50">
              <p className="text-xs text-zinc-500 mb-1.5 uppercase tracking-wide">Recommendations</p>
              {analysis.recommendations.map((r, i) => (
                <div key={i} className="flex gap-2 text-zinc-400">
                  <span className="text-green-400 shrink-0">✓</span>
                  <span>{r}</span>
                </div>
              ))}
            </div>
          ) : null}
        </Section>
      ) : null}

      {/* Fact check */}
      {fact_check?.assessment && (
        <Section title={`✅ Fact Check ${accuracy !== null ? `— ${Math.round(accuracy * 100)}% accuracy` : ''}`}>
          <p className={clsx(
            'mb-2 font-medium',
            accuracy !== null && accuracy >= 0.7 ? 'text-green-400' : 'text-yellow-400'
          )}>
            {fact_check.assessment}
          </p>
          {fact_check.claims?.slice(0, 5).map((c, i) => (
            <div key={i} className="flex items-start gap-2 py-1 border-b border-zinc-700/30 last:border-0">
              {verdictIcon(c.verdict)}
              <span className="text-zinc-400 text-xs">{c.claim}</span>
              <span className={clsx(
                'ml-auto text-xs shrink-0',
                c.verdict === 'VERIFIED' ? 'text-green-500' :
                c.verdict === 'CONTRADICTED' ? 'text-red-500' : 'text-yellow-500'
              )}>{c.verdict}</span>
            </div>
          ))}
        </Section>
      )}

      {/* Sources */}
      {sources?.length ? (
        <Section title={`🔗 Sources (${sources.length})`}>
          <div className="space-y-1.5">
            {sources.slice(0, 8).map((s, i) => (
              <div key={i} className="flex items-center gap-2">
                <span className={clsx(
                  'text-xs px-1.5 py-0.5 rounded shrink-0',
                  s.source_type === 'web' ? 'bg-blue-500/20 text-blue-400' : 'bg-purple-500/20 text-purple-400'
                )}>
                  {s.source_type === 'web' ? 'web' : 'kb'}
                </span>
                {s.url ? (
                  <a href={s.url} target="_blank" rel="noreferrer"
                    className="text-zinc-400 hover:text-zinc-200 truncate flex items-center gap-1 text-xs">
                    {s.title || s.url}
                    <ExternalLink className="w-3 h-3 shrink-0" />
                  </a>
                ) : (
                  <span className="text-zinc-500 truncate text-xs">{s.title}</span>
                )}
              </div>
            ))}
          </div>
        </Section>
      ) : null}

      {/* Cost */}
      {cost_summary?.total_cost_usd !== undefined && (
        <div className="flex items-center gap-3 text-xs text-zinc-600 pt-1 px-1">
          <span>{cost_summary.total_tokens?.toLocaleString()} tokens</span>
          <span>·</span>
          <span>${cost_summary.total_cost_usd.toFixed(4)}</span>
          <span>·</span>
          <span>{cost_summary.num_calls} LLM calls</span>
        </div>
      )}
    </div>
  )
}
