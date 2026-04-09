import { clsx } from 'clsx'
import { AlertCircle, Sparkles } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { AgentActivityCards } from './AgentActivityCards'
import { RichResult } from './RichResult'
import type { ChatMessage, Intent } from '../../types/chat'

interface Props { message: ChatMessage }

const INTENT_META: Record<Intent, { label: string; icon: string; tone: string }> = {
  simple:   { label: 'Chat',     icon: '💬', tone: 'simple' },
  meta:     { label: 'Inventory',icon: '📚', tone: 'meta' },
  document: { label: 'Document', icon: '📄', tone: 'document' },
  complex:  { label: 'Research', icon: '🔬', tone: 'complex' },
  research: { label: 'Research', icon: '🔬', tone: 'complex' },
}

export function MessageBubble({ message }: Props) {
  const isUser = message.role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end animate-fade-in-up">
        <div
          className="max-w-[78%] px-4 py-3 rounded-3xl rounded-br-md text-[0.95rem] leading-relaxed text-[color:var(--accent-fg)] shadow-[var(--shadow-sm)]"
          style={{ background: 'var(--accent)' }}
        >
          {message.content}
        </div>
      </div>
    )
  }

  const meta = message.intent ? INTENT_META[message.intent] : null

  return (
    <div className="flex gap-3 max-w-full animate-fade-in-up">
      {/* Avatar — copper gradient orb */}
      <div
        className="w-9 h-9 rounded-full flex items-center justify-center shrink-0 mt-0.5 shadow-[var(--shadow-sm)] border border-th"
        style={{
          background:
            'radial-gradient(circle at 30% 20%, var(--accent-strong), var(--accent) 60%, var(--surface-overlay) 100%)',
        }}
        aria-label="IntelliResearch"
      >
        <Sparkles className="w-4 h-4 text-[color:var(--accent-fg)]" strokeWidth={2.5} />
      </div>

      <div className="flex-1 min-w-0 pt-0.5">
        {/* Intent badge */}
        {meta && (
          <span
            className="pill mb-2"
            style={{
              borderColor: `color-mix(in oklch, var(--intent-${meta.tone}) 40%, var(--border))`,
              color: `var(--intent-${meta.tone})`,
              background: `color-mix(in oklch, var(--intent-${meta.tone}) 12%, transparent)`,
            }}
          >
            <span aria-hidden>{meta.icon}</span>
            <span>{meta.label}</span>
          </span>
        )}

        {/* Thinking shimmer */}
        {message.thinking && !message.agents && (
          <div className="my-1 space-y-2 max-w-[480px]">
            <div className="h-3 rounded animate-shimmer" />
            <div className="h-3 rounded animate-shimmer w-4/5" />
            <div className="h-3 rounded animate-shimmer w-2/3" />
          </div>
        )}

        {/* Agent activity timeline */}
        {message.agents && <AgentActivityCards agents={message.agents} />}

        {/* Text reply */}
        {message.content && !message.thinking && (
          <div className="prose-ir max-w-none">
            <ReactMarkdown>{message.content}</ReactMarkdown>
          </div>
        )}

        {/* Source pills (deduped by file in backend) */}
        {message.sources && message.sources.length > 0 && !message.result && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {message.sources.slice(0, 8).map((src, i) => (
              <span key={i} className="pill" title={src.title}>
                <span aria-hidden>📎</span>
                <span className="max-w-[200px] truncate">{src.title}</span>
                {src.chunk_count && src.chunk_count > 1 && (
                  <span className="text-muted-th">×{src.chunk_count}</span>
                )}
              </span>
            ))}
          </div>
        )}

        {/* Rich research result */}
        {message.result && <RichResult message={message} />}

        {/* Error */}
        {message.error && (
          <div
            className={clsx(
              'flex items-start gap-2 text-sm mt-2 px-3 py-2 rounded-xl border',
              'bg-[color:var(--danger-soft)] border-[color:var(--danger-soft)] text-[color:var(--danger)]',
            )}
          >
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{message.error}</span>
          </div>
        )}
      </div>
    </div>
  )
}
