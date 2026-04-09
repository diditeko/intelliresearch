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
    <div className="relative flex h-screen overflow-hidden bg-app text-primary-th">
      {/* Ambient atmosphere — soft copper aurora behind everything */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-60"
        style={{
          background:
            'radial-gradient(900px 500px at 15% 10%, color-mix(in oklch, var(--accent) 12%, transparent), transparent 60%), radial-gradient(700px 400px at 85% 90%, color-mix(in oklch, var(--accent-strong) 10%, transparent), transparent 60%)',
        }}
      />

      {/* Sidebar */}
      <ChatSidebar
        sessions={sessions}
        activeId={activeSessionId}
        onSelect={id => dispatch(selectSession(id))}
        onNew={() => dispatch(newSession())}
      />

      {/* Main area */}
      <div className="relative flex flex-col flex-1 min-w-0">
        {/* Top bar */}
        <header className="glass flex items-center px-6 py-3 border-b border-th shrink-0">
          <div className="flex-1 min-w-0">
            <h1 className="font-display text-[1.05rem] tracking-tight text-primary-th truncate">
              {activeSession?.title ?? 'New chat'}
            </h1>
            <p className="text-[0.65rem] uppercase tracking-[0.14em] text-muted-th">
              {activeSession?.messages.length
                ? `${activeSession.messages.length} message${activeSession.messages.length === 1 ? '' : 's'}`
                : 'Start a new conversation'}
            </p>
          </div>

          <div className="flex items-center gap-2 ml-3">
            <AgentStatusBadge />

            {/* Docs toggle */}
            <button
              type="button"
              onClick={() => setDocsOpen(o => !o)}
              className={clsx(
                'flex items-center gap-1.5 px-3 py-1.5 rounded-2xl text-xs border transition-all duration-200',
                docsOpen
                  ? 'btn-accent border-transparent'
                  : 'border-th bg-card-th text-muted-th hover:border-strong-th hover:text-primary-th',
              )}
              title="Documents"
            >
              <Paperclip className="w-3.5 h-3.5" />
              <span>Docs</span>
            </button>

            {/* Theme toggle */}
            <button
              type="button"
              onClick={toggle}
              className="w-9 h-9 rounded-2xl flex items-center justify-center border border-th bg-card-th text-accent-th transition-all duration-200 hover:border-strong-th hover:shadow-[var(--shadow-sm)]"
              title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
              aria-label="Toggle theme"
            >
              {theme === 'dark'
                ? <Sun className="w-4 h-4" />
                : <Moon className="w-4 h-4" />
              }
            </button>

            {/* WS status pill */}
            <div className="pill" title={chatSocket.connected ? 'Connected' : 'Connecting'}>
              <span
                className="w-1.5 h-1.5 rounded-full"
                style={{
                  background: chatSocket.connected ? 'var(--success)' : 'var(--text-faint)',
                  boxShadow: chatSocket.connected
                    ? '0 0 0 3px color-mix(in oklch, var(--success) 22%, transparent)'
                    : 'none',
                }}
              />
              <span className="hidden sm:inline">
                {chatSocket.connected ? 'Live' : 'Connecting'}
              </span>
            </div>
          </div>
        </header>

        {/* Body */}
        <div className="relative flex flex-1 min-h-0">
          <div className="flex flex-col flex-1 min-w-0">
            <MessageList messages={activeSession?.messages ?? []} />

            <div className="shrink-0 px-6 pb-6 pt-3 border-t border-th bg-app">
              <div className="max-w-3xl mx-auto">
                <ChatInput
                  onSend={handleSend}
                  disabled={isBusy}
                  placeholder={isBusy ? 'Research in progress…' : undefined}
                />
                <p className="text-[10px] text-center mt-2 text-muted-th tracking-wide">
                  IntelliResearch may produce inaccurate information about people, places, or facts.
                </p>
              </div>
            </div>
          </div>

          {docsOpen && <DocumentPanel onClose={() => setDocsOpen(false)} />}
        </div>
      </div>
    </div>
  )
}
