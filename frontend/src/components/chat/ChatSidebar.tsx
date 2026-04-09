import { Plus, MessageSquare } from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import { useTheme } from '../../contexts/ThemeContext'
import type { ChatSession } from '../../types/chat'

interface Props {
  sessions: ChatSession[]
  activeId: string | null
  onSelect: (id: string) => void
  onNew: () => void
}

export function ChatSidebar({ sessions, activeId, onSelect, onNew }: Props) {
  const { theme } = useTheme()
  const dark = theme === 'dark'

  return (
    <aside className={clsx(
      'w-64 flex flex-col h-full border-r transition-colors duration-200',
      dark ? 'bg-zinc-900 border-zinc-800' : 'bg-slate-100 border-slate-200',
    )}>
      {/* Header */}
      <div className={clsx(
        'flex items-center justify-between px-4 py-4 border-b',
        dark ? 'border-zinc-800' : 'border-slate-200',
      )}>
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-purple-500 to-blue-600 flex items-center justify-center">
            <span className="text-white text-xs font-bold">IR</span>
          </div>
          <span className={clsx('text-sm font-semibold', dark ? 'text-zinc-100' : 'text-slate-800')}>
            IntelliResearch
          </span>
        </div>
        <button
          onClick={onNew}
          className={clsx(
            'p-1.5 rounded-lg transition-colors',
            dark
              ? 'hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200'
              : 'hover:bg-slate-200 text-slate-500 hover:text-slate-700',
          )}
          title="New chat"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>

      {/* Session list */}
      <div className="flex-1 overflow-y-auto py-2">
        {sessions.length === 0 ? (
          <p className={clsx('text-xs px-4 py-3', dark ? 'text-zinc-600' : 'text-slate-400')}>
            No chats yet
          </p>
        ) : (
          sessions.map(s => (
            <button
              key={s.id}
              onClick={() => onSelect(s.id)}
              className={clsx(
                'w-full text-left px-3 py-2.5 mx-1 rounded-lg group transition-colors flex items-start gap-2.5',
                s.id === activeId
                  ? dark ? 'bg-zinc-800 text-zinc-100' : 'bg-slate-200 text-slate-900'
                  : dark
                    ? 'text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-200'
                    : 'text-slate-500 hover:bg-slate-200/70 hover:text-slate-700',
              )}
            >
              <MessageSquare className="w-3.5 h-3.5 mt-0.5 shrink-0 opacity-60" />
              <div className="flex-1 min-w-0">
                <p className="text-xs font-medium truncate">{s.title}</p>
                <p className={clsx('text-[10px] mt-0.5', dark ? 'text-zinc-600' : 'text-slate-400')}>
                  {formatDistanceToNow(new Date(s.createdAt), { addSuffix: true })}
                </p>
              </div>
            </button>
          ))
        )}
      </div>

      {/* Footer */}
      <div className={clsx('px-4 py-3 border-t', dark ? 'border-zinc-800' : 'border-slate-200')}>
        <p className={clsx('text-[10px] text-center', dark ? 'text-zinc-600' : 'text-slate-400')}>
          Multi-agent AI research platform
        </p>
      </div>
    </aside>
  )
}
