import { createSlice, PayloadAction } from '@reduxjs/toolkit'
import { v4 as uuidv4 } from 'uuid'
import type {
  ChatMessage, ChatSession, AgentCard, AgentName,
  Source, WsServerMsg, Intent,
} from '../../types/chat'

const AGENT_ORDER: AgentName[] = ['research', 'analyst', 'fact_checker', 'visualizer', 'writer']
const AGENT_LABELS: Record<AgentName, { label: string; emoji: string }> = {
  research:     { label: 'Researching',   emoji: '🔍' },
  analyst:      { label: 'Analysing',     emoji: '📊' },
  fact_checker: { label: 'Fact-checking', emoji: '✅' },
  visualizer:   { label: 'Visualising',   emoji: '📈' },
  writer:       { label: 'Writing',       emoji: '✍️' },
}

export interface AgentRecord {
  runs: number
  success: number
  failed: number
}

export interface AgentStats {
  totalQueries: number
  successCount: number
  failedCount: number
  activeAgents: string[]          // agent names currently running
  perAgent: Record<string, AgentRecord>
}

interface ChatState {
  sessions: ChatSession[]
  activeSessionId: string | null
  connected: boolean
  pendingSessionId: string | null
  agentStats: AgentStats
}

function makeSession(): ChatSession {
  return { id: uuidv4(), title: 'New chat', createdAt: new Date(), messages: [] }
}

const initial = makeSession()

const initialState: ChatState = {
  sessions: [initial],
  activeSessionId: initial.id,
  connected: false,
  pendingSessionId: null,
  agentStats: {
    totalQueries: 0,
    successCount: 0,
    failedCount: 0,
    activeAgents: [],
    perAgent: {},
  },
}

// ─── helpers ────────────────────────────────────────────────────────────────

function activeSession(state: ChatState) {
  return state.sessions.find(s => s.id === state.activeSessionId)
}

function lastAssistantMsg(session: ChatSession) {
  for (let i = session.messages.length - 1; i >= 0; i--) {
    if (session.messages[i].role === 'assistant') return session.messages[i]
  }
  return null
}

function initAgentCards(): AgentCard[] {
  return AGENT_ORDER.map(name => ({
    name,
    ...AGENT_LABELS[name],
    status: 'waiting' as const,
  }))
}

// ─── slice ───────────────────────────────────────────────────────────────────

export const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    // Connection status
    setConnected(state, { payload }: PayloadAction<boolean>) {
      state.connected = payload
    },

    // Start a new chat session in the sidebar
    newSession(state) {
      const s = makeSession()
      state.sessions.unshift(s)
      state.activeSessionId = s.id
    },

    // Switch active session
    selectSession(state, { payload }: PayloadAction<string>) {
      state.activeSessionId = payload
    },

    // User sends a message
    addUserMessage(state, { payload }: PayloadAction<{ content: string; wsSessionId: string }>) {
      const session = activeSession(state)
      if (!session) return
      state.pendingSessionId = payload.wsSessionId

      // Update title from first user message
      if (session.messages.length === 0) {
        session.title = payload.content.slice(0, 40) + (payload.content.length > 40 ? '…' : '')
      }

      session.messages.push({
        id: uuidv4(),
        role: 'user',
        content: payload.content,
        timestamp: new Date(),
      })

      // Placeholder assistant message (thinking)
      session.messages.push({
        id: uuidv4(),
        role: 'assistant',
        content: '',
        timestamp: new Date(),
        thinking: true,
      })
    },

    // Handle every WS server message
    applyWsMessage(state, { payload }: PayloadAction<WsServerMsg>) {
      const session = activeSession(state)
      if (!session) return
      const msg = lastAssistantMsg(session)
      if (!msg) return

      const stats = state.agentStats

      switch (payload.type) {
        case 'thinking':
          msg.thinking = true
          break

        case 'intent':
          msg.thinking = false
          msg.intent = payload.intent as Intent
          // Both "research" (legacy) and "complex" (new SmartOrchestrator) trigger
          // the multi-agent pipeline UI.
          if (payload.intent === 'research' || payload.intent === 'complex') {
            msg.agents = initAgentCards()
          } else {
            msg.agents = undefined
          }
          // count every classified query
          stats.totalQueries++
          break

        case 'agent_start': {
          msg.thinking = false
          if (!msg.agents) msg.agents = initAgentCards()
          const card = msg.agents.find(a => a.name === payload.agent)
          if (card) {
            card.status = 'running'
            card.startedAt = Date.now()
            card.completedAt = undefined
          }
          // track active agents
          if (!stats.activeAgents.includes(payload.agent)) {
            stats.activeAgents.push(payload.agent)
          }
          const rec = stats.perAgent[payload.agent] ?? { runs: 0, success: 0, failed: 0 }
          rec.runs++
          stats.perAgent[payload.agent] = rec
          break
        }

        case 'agent_done': {
          const card = msg.agents?.find(a => a.name === payload.agent)
          if (card) {
            card.status = 'done'
            card.completedAt = Date.now()
          }
          stats.activeAgents = stats.activeAgents.filter(a => a !== payload.agent)
          const rec = stats.perAgent[payload.agent] ?? { runs: 0, success: 0, failed: 0 }
          rec.success++
          stats.perAgent[payload.agent] = rec
          break
        }

        case 'agent_failed': {
          const card = msg.agents?.find(a => a.name === payload.agent)
          if (card) {
            card.status = 'failed'
            card.error = payload.error
            card.completedAt = Date.now()
          }
          stats.activeAgents = stats.activeAgents.filter(a => a !== payload.agent)
          const rec = stats.perAgent[payload.agent] ?? { runs: 0, success: 0, failed: 0 }
          rec.failed++
          stats.perAgent[payload.agent] = rec
          break
        }

        case 'reply':
          msg.thinking = false
          msg.content = payload.content
          if (payload.sources?.length) msg.sources = payload.sources as Source[]
          stats.successCount++
          state.pendingSessionId = null
          break

        case 'result':
          msg.thinking = false
          msg.content = payload.report?.executive_summary || payload.report?.title || 'Research complete.'
          msg.result = {
            report: payload.report,
            research: payload.research,
            analysis: payload.analysis,
            fact_check: payload.fact_check,
            cost_summary: payload.cost_summary,
          }
          if (payload.research?.sources) msg.sources = payload.research.sources as Source[]
          msg.agents?.forEach(a => {
            if (a.status !== 'failed') {
              a.status = 'done'
              if (!a.completedAt) a.completedAt = Date.now()
            }
          })
          stats.successCount++
          stats.activeAgents = []
          state.pendingSessionId = null
          break

        case 'error':
          msg.thinking = false
          msg.error = payload.content
          msg.agents?.forEach(a => { if (a.status === 'running') a.status = 'failed' })
          stats.failedCount++
          stats.activeAgents = []
          state.pendingSessionId = null
          break
      }
    },
  },
})

export const { setConnected, newSession, selectSession, addUserMessage, applyWsMessage } = chatSlice.actions
export default chatSlice.reducer
