import { Plus, MessageSquare, Sparkles } from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import type { ChatSession } from '../../types/chat'

interface Props {
  sessions: ChatSession[]
  activeId: string | null
  onSelect: (id: string) => void
  onNew: () => void
}

/**
 * Premium sidebar — token-driven, supports both light and dark themes via
 * CSS variables. Uses surface tokens instead of hardcoded zinc/slate.
 */
export function ChatSidebar({ sessions, activeId, onSelect, onNew }: Props) {
  return (
    <aside className="relative w-64 flex flex-col h-full border-r border-th bg-card-th z-10">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-4 border-b border-th">
        <div className="flex items-center gap-2.5 min-w-0">
          <div
            className="w-8 h-8 rounded-xl flex items-center justify-center shrink-0 shadow-[var(--shadow-sm)]"
            style={{
              background:
                'radial-gradient(circle at 30% 20%, var(--accent-strong), var(--accent) 60%, var(--surface-overlay) 100%)',
            }}
            aria-hidden
          >
            <Sparkles className="w-4 h-4 text-[color:var(--accent-fg)]" strokeWidth={2.5} />
          </div>
          <div className="min-w-0">
            <p className="font-display text-[0.95rem] tracking-tight text-primary-th truncate leading-tight">
              IntelliResearch
            </p>
            <p className="text-[0.6rem] uppercase tracking-[0.14em] text-muted-th">
              Workspace
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onNew}
          className="w-8 h-8 rounded-xl flex items-center justify-center border border-th bg-app text-accent-th transition-all duration-200 hover:border-strong-th hover:shadow-[var(--shadow-sm)]"
          title="New chat"
          aria-label="New chat"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>

      {/* Section label */}
      <div className="px-4 pt-4 pb-2">
        <p className="text-[0.6rem] uppercase tracking-[0.14em] text-muted-th">
          Recent
        </p>
      </div>

      {/* Session list */}
      <div className="flex-1 overflow-y-auto px-2 pb-2">
        {sessions.length === 0 ? (
          <p className="text-xs px-3 py-3 text-muted-th">No chats yet</p>
        ) : (
          <div className="space-y-1">
            {sessions.map(s => {
              const active = s.id === activeId
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => onSelect(s.id)}
                  className={clsx(
                    'w-full text-left px-3 py-2.5 rounded-xl group transition-all duration-200 flex items-start gap-2.5 border',
                    active
                      ? 'border-[color:var(--accent-soft)] bg-[color:var(--accent-soft)] text-primary-th'
                      : 'border-transparent text-muted-th hover:bg-overlay-th hover:text-primary-th hover:border-th',
                  )}
                >
                  <MessageSquare
                    className={clsx(
                      'w-3.5 h-3.5 mt-0.5 shrink-0 transition-colors',
                      active ? 'text-accent-th' : 'opacity-60',
                    )}
                  />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-medium truncate">{s.title}</p>
                    <p className="text-[10px] mt-0.5 text-muted-th">
                      {formatDistanceToNow(new Date(s.createdAt), { addSuffix: true })}
                    </p>
                  </div>
                </button>
              )
            })}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="px-4 py-3 border-t border-th">
        <p className="text-[10px] text-center text-muted-th">
          Multi-agent AI research platform
        </p>
      </div>
    </aside>
  )
}
