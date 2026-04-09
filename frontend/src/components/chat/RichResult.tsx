import { useState, ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import {
  ChevronDown, ChevronRight, ExternalLink, CheckCircle,
  AlertTriangle, XCircle, FileText, Lightbulb, ShieldCheck, Link2, Coins,
} from 'lucide-react'
import { clsx } from 'clsx'
import type { ChatMessage } from '../../types/chat'

interface Props { message: ChatMessage }

interface SectionProps {
  title: string
  icon: ReactNode
  count?: number
  defaultOpen?: boolean
  children: ReactNode
}

/**
 * Premium collapsible section card.
 * Token-driven so it adapts to both themes via CSS variables.
 */
function Section({ title, icon, count, defaultOpen = false, children }: SectionProps) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="surface overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium text-primary-th hover:bg-overlay-th transition-colors text-left"
        aria-expanded={open}
      >
        <span className="text-accent-th shrink-0">{icon}</span>
        <span className="flex-1 truncate">{title}</span>
        {count !== undefined && (
          <span className="pill text-[0.65rem]">{count}</span>
        )}
        {open
          ? <ChevronDown className="w-4 h-4 shrink-0 text-muted-th" />
          : <ChevronRight className="w-4 h-4 shrink-0 text-muted-th" />}
      </button>
      {open && (
        <div className="px-5 py-4 border-t border-th text-sm text-primary-th leading-relaxed">
          {children}
        </div>
      )}
    </div>
  )
}

function verdictIcon(v: string) {
  if (v === 'VERIFIED') return <CheckCircle className="w-3.5 h-3.5 text-[color:var(--success)] shrink-0" />
  if (v === 'CONTRADICTED') return <XCircle className="w-3.5 h-3.5 text-[color:var(--danger)] shrink-0" />
  return <AlertTriangle className="w-3.5 h-3.5 text-[color:var(--warning)] shrink-0" />
}

export function RichResult({ message }: Props) {
  const { result, sources } = message
  if (!result) return null

  const { report, research, analysis, fact_check, cost_summary } = result
  const accuracy = fact_check?.overall_accuracy ?? null
  const accuracyPct = accuracy !== null ? Math.round(accuracy * 100) : null

  return (
    <div className="mt-4 space-y-2.5">
      {/* Hero metric strip */}
      {(accuracyPct !== null || cost_summary?.total_cost_usd !== undefined) && (
        <div className="surface flex flex-wrap gap-4 px-5 py-3 text-xs">
          {accuracyPct !== null && (
            <Metric
              label="Accuracy"
              value={`${accuracyPct}%`}
              tone={accuracyPct >= 70 ? 'success' : 'warning'}
            />
          )}
          {research?.sources?.length !== undefined && (
            <Metric label="Sources" value={String(research.sources.length)} />
          )}
          {analysis?.insights?.length !== undefined && (
            <Metric label="Insights" value={String(analysis.insights.length)} />
          )}
          {cost_summary?.total_cost_usd !== undefined && (
            <Metric
              label="Cost"
              value={`$${cost_summary.total_cost_usd.toFixed(4)}`}
            />
          )}
          {cost_summary?.total_tokens !== undefined && (
            <Metric
              label="Tokens"
              value={cost_summary.total_tokens.toLocaleString()}
            />
          )}
        </div>
      )}

      {/* Full report */}
      {report?.full_report && (
        <Section title="Full report" icon={<FileText className="w-4 h-4" />} defaultOpen>
          <div className="prose-ir max-w-none">
            <ReactMarkdown>{report.full_report}</ReactMarkdown>
          </div>
        </Section>
      )}

      {/* Key findings */}
      {research?.key_finding?.length ? (
        <Section
          title="Key findings"
          icon={<Lightbulb className="w-4 h-4" />}
          count={research.key_finding.length}
        >
          <ul className="space-y-2">
            {research.key_finding.map((f, i) => (
              <li key={i} className="flex gap-2.5">
                <span
                  className="w-5 h-5 shrink-0 rounded-full text-[0.65rem] flex items-center justify-center font-semibold"
                  style={{
                    background: 'color-mix(in oklch, var(--accent) 16%, transparent)',
                    color: 'var(--accent)',
                  }}
                >
                  {i + 1}
                </span>
                <span className="text-primary-th">{f}</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {/* Analysis insights */}
      {analysis?.insights?.length ? (
        <Section
          title="Analysis & recommendations"
          icon={<Lightbulb className="w-4 h-4" />}
          count={analysis.insights.length}
        >
          <div className="space-y-2">
            {analysis.insights.map((ins, i) => (
              <div key={i} className="flex gap-2.5">
                <span className="text-accent-th shrink-0">→</span>
                <span>{ins}</span>
              </div>
            ))}
          </div>
          {analysis.recommendations?.length ? (
            <div className="mt-4 pt-4 border-t border-th">
              <p className="text-[0.65rem] uppercase tracking-[0.14em] text-muted-th mb-2">
                Recommendations
              </p>
              <div className="space-y-1.5">
                {analysis.recommendations.map((r, i) => (
                  <div key={i} className="flex gap-2.5">
                    <span className="text-[color:var(--success)] shrink-0">✓</span>
                    <span>{r}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </Section>
      ) : null}

      {/* Fact check */}
      {fact_check?.assessment && (
        <Section
          title={`Fact check${accuracyPct !== null ? ` · ${accuracyPct}%` : ''}`}
          icon={<ShieldCheck className="w-4 h-4" />}
          count={fact_check.claims?.length}
        >
          <p
            className={clsx(
              'mb-3 font-medium',
              accuracyPct !== null && accuracyPct >= 70
                ? 'text-[color:var(--success)]'
                : 'text-[color:var(--warning)]',
            )}
          >
            {fact_check.assessment}
          </p>
          <div className="space-y-1.5">
            {fact_check.claims?.slice(0, 8).map((c, i) => (
              <div
                key={i}
                className="flex items-start gap-2 py-2 border-b border-th last:border-0"
              >
                {verdictIcon(c.verdict)}
                <span className="text-primary-th text-xs flex-1">{c.claim}</span>
                <span
                  className={clsx(
                    'text-[0.65rem] uppercase tracking-wide shrink-0 ml-2',
                    c.verdict === 'VERIFIED' && 'text-[color:var(--success)]',
                    c.verdict === 'CONTRADICTED' && 'text-[color:var(--danger)]',
                    c.verdict !== 'VERIFIED' &&
                      c.verdict !== 'CONTRADICTED' &&
                      'text-[color:var(--warning)]',
                  )}
                >
                  {c.verdict}
                </span>
              </div>
            ))}
          </div>
        </Section>
      )}

      {/* Sources */}
      {sources?.length ? (
        <Section
          title="Sources"
          icon={<Link2 className="w-4 h-4" />}
          count={sources.length}
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {sources.slice(0, 12).map((s, i) => (
              <div
                key={i}
                className="flex items-center gap-2 px-3 py-2 rounded-xl border border-th bg-card-th"
              >
                <span
                  className="text-[0.6rem] uppercase tracking-wide px-1.5 py-0.5 rounded-md shrink-0"
                  style={{
                    background:
                      s.source_type === 'web'
                        ? 'color-mix(in oklch, var(--intent-complex) 18%, transparent)'
                        : 'color-mix(in oklch, var(--intent-document) 18%, transparent)',
                    color:
                      s.source_type === 'web'
                        ? 'var(--intent-complex)'
                        : 'var(--intent-document)',
                  }}
                >
                  {s.source_type === 'web' ? 'web' : 'kb'}
                </span>
                {s.url ? (
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-primary-th hover:text-accent-th truncate flex items-center gap-1 text-xs flex-1"
                  >
                    {s.title || s.url}
                    <ExternalLink className="w-3 h-3 shrink-0" />
                  </a>
                ) : (
                  <span className="text-primary-th truncate text-xs flex-1">
                    {s.title}
                  </span>
                )}
                {s.chunk_count && s.chunk_count > 1 && (
                  <span className="text-muted-th text-[0.65rem] tabular-nums shrink-0">
                    ×{s.chunk_count}
                  </span>
                )}
              </div>
            ))}
          </div>
        </Section>
      ) : null}

      {/* Cost summary */}
      {cost_summary?.num_calls !== undefined && (
        <div className="flex items-center gap-2 text-[0.7rem] text-muted-th px-1 pt-1">
          <Coins className="w-3 h-3" />
          <span>{cost_summary.num_calls} LLM calls</span>
        </div>
      )}
    </div>
  )
}

function Metric({
  label,
  value,
  tone,
}: {
  label: string
  value: string
  tone?: 'success' | 'warning'
}) {
  const color =
    tone === 'success'
      ? 'var(--success)'
      : tone === 'warning'
        ? 'var(--warning)'
        : 'var(--accent)'
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[0.6rem] uppercase tracking-[0.14em] text-muted-th">
        {label}
      </span>
      <span className="font-display text-base tabular-nums" style={{ color }}>
        {value}
      </span>
    </div>
  )
}
