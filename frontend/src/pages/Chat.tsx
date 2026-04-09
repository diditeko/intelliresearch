import { useEffect, useCallback, useState } from 'react'
import { v4 as uuidv4 } from 'uuid'
import { Paperclip, Sun, Moon } from 'lucide-react'
import { clsx } from 'clsx'
import { useTheme } from '../contexts/ThemeContext'
import { ChatSidebar } from '../components/chat/ChatSidebar'
import { MessageList } from '../components/chat/MessageList'
import { ChatInput } from '../components/chat/ChatInput'
import { DocumentPanel } from '../components/chat/DocumentPanel'
import { AgentStatusBadge } from '../components/chat/AgentStatusBadge'
import { chatSocket } from '../services/chatSocket'
import { useAppDispatch, useAppSelector } from '../store/store'
import {
  newSession, selectSession, addUserMessage, applyWsMessage, setConnected,
} from '../store/slices/chatSlice'
import type { WsServerMsg } from '../types/chat'

export default function Chat() {
  const dispatch = useAppDispatch()
  const { sessions, activeSessionId, pendingSessionId } = useAppSelector(s => s.chat)
  const activeSession = sessions.find(s => s.id === activeSessionId)
  const isBusy = pendingSessionId !== null
  const [docsOpen, setDocsOpen] = useState(false)
  const { theme, toggle } = useTheme()

  useEffect(() => {
    chatSocket.connect()
    dispatch(setConnected(chatSocket.connected))
    const unsub = chatSocket.subscribe((msg: WsServerMsg) => {
      dispatch(applyWsMessage(msg))
    })
    return () => { unsub() }
  }, [dispatch])

  const handleSend = useCallback((content: string) => {
    const wsSessionId = uuidv4()
    dispatch(addUserMessage({ content, wsSessionId }))
    chatSocket.send({ type: 'message', content, session_id: wsSessionId })
  }, [dispatch])

  return (
    <div className={clsx(
      'flex h-screen overflow-hidden transition-colors duration-200',
      theme === 'dark' ? 'bg-zinc-950 text-zinc-100' : 'bg-slate-50 text-slate-900',
    )}>
      {/* Sidebar */}
      <ChatSidebar
        sessions={sessions}
        activeId={activeSessionId}
        onSelect={id => dispatch(selectSession(id))}
        onNew={() => dispatch(newSession())}
      />

      {/* Main area */}
      <div className="flex flex-col flex-1 min-w-0">
        {/* Top bar */}
        <header className={clsx(
          'flex items-center px-5 py-3 border-b shrink-0 backdrop-blur-sm',
          theme === 'dark'
            ? 'border-zinc-800 bg-zinc-900/60'
            : 'border-slate-200 bg-white/80',
        )}>
          <div className="flex-1 min-w-0">
            <h1 className={clsx(
              'text-sm font-medium truncate',
              theme === 'dark' ? 'text-zinc-200' : 'text-slate-800',
            )}>
              {activeSession?.title ?? 'New chat'}
            </h1>
          </div>

          <div className="flex items-center gap-2 ml-3">
            {/* Agent status */}
            <AgentStatusBadge />

            {/* Docs toggle */}
            <button
              onClick={() => setDocsOpen(o => !o)}
              className={clsx(
                'flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs transition-colors',
                docsOpen
                  ? 'bg-purple-500/20 text-purple-500'
                  : theme === 'dark'
                    ? 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-200'
                    : 'text-slate-500 hover:bg-slate-100 hover:text-slate-700',
              )}
              title="Documents"
            >
              <Paperclip className="w-3.5 h-3.5" />
              <span>Docs</span>
            </button>

            {/* Theme toggle */}
            <button
              onClick={toggle}
              className={clsx(
                'p-2 rounded-lg transition-colors',
                theme === 'dark'
                  ? 'text-zinc-400 hover:bg-zinc-800 hover:text-yellow-400'
                  : 'text-slate-500 hover:bg-slate-100 hover:text-amber-500',
              )}
              title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
            >
              {theme === 'dark'
                ? <Sun className="w-4 h-4" />
                : <Moon className="w-4 h-4" />
              }
            </button>

            {/* WS status */}
            <div className="flex items-center gap-1.5">
              <span className={clsx(
                'w-2 h-2 rounded-full',
                chatSocket.connected ? 'bg-green-500' : 'bg-zinc-500',
              )} />
              <span className={clsx(
                'text-xs',
                theme === 'dark' ? 'text-zinc-500' : 'text-slate-400',
              )}>
                {chatSocket.connected ? 'Connected' : 'Connecting…'}
              </span>
            </div>
          </div>
        </header>

        {/* Body */}
        <div className="flex flex-1 min-h-0">
          <div className="flex flex-col flex-1 min-w-0">
            <MessageList messages={activeSession?.messages ?? []} />
            <div className={clsx(
              'shrink-0 px-4 pb-4 pt-2 border-t',
              theme === 'dark'
                ? 'border-zinc-800 bg-zinc-900/40'
                : 'border-slate-200 bg-white/60',
            )}>
              <ChatInput
                onSend={handleSend}
                disabled={isBusy}
                placeholder={isBusy ? 'Research in progress…' : undefined}
              />
              <p className={clsx(
                'text-[10px] text-center mt-2',
                theme === 'dark' ? 'text-zinc-700' : 'text-slate-400',
              )}>
                IntelliResearch · Press Enter to send · Shift+Enter for new line
              </p>
            </div>
          </div>

          {docsOpen && <DocumentPanel onClose={() => setDocsOpen(false)} />}
        </div>
      </div>
    </div>
  )
}
