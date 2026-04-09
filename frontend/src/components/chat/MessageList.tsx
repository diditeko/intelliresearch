import { useEffect, useRef } from 'react'
import { Sparkles, Search, FileText, BarChart3 } from 'lucide-react'
import { MessageBubble } from './MessageBubble'
import type { ChatMessage } from '../../types/chat'

interface Props { messages: ChatMessage[] }

interface StarterPrompt {
  icon: typeof Sparkles
  label: string
  prompt: string
  tone: 'simple' | 'meta' | 'document' | 'complex'
}

const STARTERS: StarterPrompt[] = [
  {
    icon: Sparkles,
    label: 'Quick chat',
    prompt: 'Hi! What can you do?',
    tone: 'simple',
  },
  {
    icon: FileText,
    label: 'Inventory',
    prompt: 'How many documents do I have in the knowledge base?',
    tone: 'meta',
  },
  {
    icon: Search,
    label: 'Document Q&A',
    prompt: 'Summarize the key findings in my latest report.',
    tone: 'document',
  },
  {
    icon: BarChart3,
    label: 'Deep research',
    prompt: 'Analyze the Indonesian fintech market and recent trends.',
    tone: 'complex',
  },
]

export function MessageList({ messages }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) {
    return (
      <div className="flex-1 overflow-y-auto">
        <div className="max-w-3xl mx-auto px-6 py-16 flex flex-col items-center text-center">
          {/* Logo orb */}
          <div
            className="w-16 h-16 rounded-3xl flex items-center justify-center shadow-[var(--shadow-md)] border border-th mb-6 animate-fade-in-up"
            style={{
              background:
                'radial-gradient(circle at 30% 20%, var(--accent-strong), var(--accent) 60%, var(--surface-overlay) 100%)',
            }}
            aria-hidden
          >
            <Sparkles className="w-7 h-7 text-[color:var(--accent-fg)]" strokeWidth={2.2} />
          </div>

          {/* Greeting */}
          <h1 className="font-display text-[clamp(2rem,1.5rem+2vw,3.25rem)] leading-[1.05] tracking-tight text-primary-th animate-fade-in-up">
            Good to see you.
          </h1>
          <p
            className="mt-3 max-w-lg text-[0.95rem] leading-relaxed text-muted-th animate-fade-in-up"
            style={{ animationDelay: '80ms' }}
          >
            Ask anything — from a quick question to a multi-agent research report.
            I'll route your query to the right pipeline automatically.
          </p>

          {/* Starter cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-2xl mt-10">
            {STARTERS.map((starter, i) => {
              const Icon = starter.icon
              return (
                <div
                  key={starter.label}
                  className="surface group p-4 text-left cursor-pointer animate-fade-in-up hover:border-strong-th hover:shadow-[var(--shadow-md)] transition-all duration-200"
                  style={{ animationDelay: `${120 + i * 60}ms` }}
                >
                  <div className="flex items-center gap-2 mb-2">
                    <span
                      className="w-7 h-7 rounded-xl flex items-center justify-center border"
                      style={{
                        borderColor: `color-mix(in oklch, var(--intent-${starter.tone}) 40%, var(--border))`,
                        background: `color-mix(in oklch, var(--intent-${starter.tone}) 12%, transparent)`,
                        color: `var(--intent-${starter.tone})`,
                      }}
                    >
                      <Icon className="w-3.5 h-3.5" strokeWidth={2.2} />
                    </span>
                    <span className="text-[0.7rem] uppercase tracking-[0.12em] text-muted-th">
                      {starter.label}
                    </span>
                  </div>
                  <p className="text-sm text-primary-th leading-snug">
                    {starter.prompt}
                  </p>
                </div>
              )
            })}
          </div>

          <div className="mt-10 flex items-center gap-2 text-[0.7rem] uppercase tracking-[0.14em] text-muted-th">
            <span className="h-px w-8 bg-[color:var(--border)]" />
            <span>Powered by Claude · Sonnet & Haiku</span>
            <span className="h-px w-8 bg-[color:var(--border)]" />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="max-w-3xl mx-auto px-6 py-8 space-y-6">
        {messages.map(msg => (
          <MessageBubble key={msg.id} message={msg} />
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
