import { useEffect, useRef } from 'react'
import { clsx } from 'clsx'
import { MessageBubble } from './MessageBubble'
import { useTheme } from '../../contexts/ThemeContext'
import type { ChatMessage } from '../../types/chat'

interface Props { messages: ChatMessage[] }

export function MessageList({ messages }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)
  const { theme } = useTheme()
  const dark = theme === 'dark'

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (messages.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 text-center px-6">
        <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-purple-500 to-blue-600 flex items-center justify-center text-white text-2xl">
          🔬
        </div>
        <div>
          <h2 className={clsx('text-lg font-semibold', dark ? 'text-zinc-200' : 'text-slate-800')}>
            IntelliResearch
          </h2>
          <p className={clsx('text-sm mt-1 max-w-sm', dark ? 'text-zinc-500' : 'text-slate-500')}>
            Ask a quick question or request a full multi-agent research report.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-2 w-full max-w-md mt-2">
          {[
            '👋  Hi, what can you do?',
            '❓  What is BCA revenue 2024?',
            '🔍  Analyze the Indonesian fintech market trends',
          ].map(hint => (
            <div
              key={hint}
              className={clsx(
                'text-xs rounded-lg px-3 py-2 border text-left',
                dark
                  ? 'text-zinc-600 bg-zinc-800/40 border-zinc-700/30'
                  : 'text-slate-500 bg-slate-100 border-slate-200',
              )}
            >
              {hint}
            </div>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 space-y-6">
      {messages.map(msg => (
        <MessageBubble key={msg.id} message={msg} />
      ))}
      <div ref={bottomRef} />
    </div>
  )
}
