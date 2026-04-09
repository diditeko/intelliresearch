import { clsx } from 'clsx'
import { Loader2, AlertCircle } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { AgentActivityCards } from './AgentActivityCards'
import { RichResult } from './RichResult'
import { useTheme } from '../../contexts/ThemeContext'
import type { ChatMessage } from '../../types/chat'

interface Props { message: ChatMessage }

const INTENT_BADGE: Record<string, string> = {
  simple:   'bg-zinc-500/20 text-zinc-400',
  document: 'bg-blue-500/20 text-blue-400',
  research: 'bg-purple-500/20 text-purple-400',
}
const INTENT_BADGE_LIGHT: Record<string, string> = {
  simple:   'bg-slate-100 text-slate-500',
  document: 'bg-blue-50 text-blue-600',
  research: 'bg-purple-50 text-purple-600',
}
const INTENT_LABEL: Record<string, string> = {
  simple:   '💬 Chat',
  document: '📄 Document',
  research: '🔬 Research',
}

export function MessageBubble({ message }: Props) {
  const { theme } = useTheme()
  const dark = theme === 'dark'
  const isUser = message.role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] bg-blue-600 text-white px-4 py-2.5 rounded-2xl rounded-br-sm text-sm leading-relaxed">
          {message.content}
        </div>
      </div>
    )
  }

  return (
    <div className="flex gap-3 max-w-[90%]">
      {/* Avatar */}
      <div className="w-7 h-7 rounded-full bg-gradient-to-br from-purple-500 to-blue-600 flex items-center justify-center text-white text-xs font-bold shrink-0 mt-0.5">
        IR
      </div>

      <div className="flex-1 min-w-0">
        {/* Intent badge */}
        {message.intent && (
          <span className={clsx(
            'inline-block text-xs px-2 py-0.5 rounded-full mb-2',
            dark
              ? (INTENT_BADGE[message.intent] ?? 'bg-zinc-700 text-zinc-400')
              : (INTENT_BADGE_LIGHT[message.intent] ?? 'bg-slate-100 text-slate-500'),
          )}>
            {INTENT_LABEL[message.intent] ?? message.intent}
          </span>
        )}

        {/* Thinking spinner */}
        {message.thinking && !message.agents && (
          <div className={clsx(
            'flex items-center gap-2 text-sm py-1',
            dark ? 'text-zinc-500' : 'text-slate-400',
          )}>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Thinking…</span>
          </div>
        )}

        {/* Agent activity cards */}
        {message.agents && <AgentActivityCards agents={message.agents} />}

        {/* Text reply */}
        {message.content && !message.thinking && (
          <div className={clsx(
            'prose prose-sm max-w-none leading-relaxed',
            dark ? 'prose-invert text-zinc-200' : 'text-slate-700',
          )}>
            <ReactMarkdown>{message.content}</ReactMarkdown>
          </div>
        )}

        {/* Rich research result */}
        {message.result && <RichResult message={message} />}

        {/* Error */}
        {message.error && (
          <div className="flex items-start gap-2 text-red-400 text-sm mt-1 bg-red-500/10 px-3 py-2 rounded-lg">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{message.error}</span>
          </div>
        )}
      </div>
    </div>
  )
}
