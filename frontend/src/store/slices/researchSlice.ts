import { createSlice, type PayloadAction } from '@reduxjs/toolkit'
import type { ResearchSession, AgentRole, AgentStatus, WsAgentProgress } from '@/types'

interface AgentProgress {
  role: AgentRole
  status: AgentStatus
  message: string
}

interface ResearchState {
  activeSession: ResearchSession | null
  agentProgress: Record<AgentRole, AgentProgress>
  isRunning: boolean
  error: string | null
}

const initialAgentProgress = (): Record<AgentRole, AgentProgress> => ({
  research: { role: 'research', status: 'idle', message: '' },
  analyst: { role: 'analyst', status: 'idle', message: '' },
  fact_checker: { role: 'fact_checker', status: 'idle', message: '' },
  visualizer: { role: 'visualizer', status: 'idle', message: '' },
  writer: { role: 'writer', status: 'idle', message: '' },
})

const initialState: ResearchState = {
  activeSession: null,
  agentProgress: initialAgentProgress(),
  isRunning: false,
  error: null,
}

const researchSlice = createSlice({
  name: 'research',
  initialState,
  reducers: {
    startResearch(state) {
      state.isRunning = true
      state.error = null
      state.activeSession = null
      state.agentProgress = initialAgentProgress()
    },
    setActiveSession(state, action: PayloadAction<ResearchSession>) {
      state.activeSession = action.payload
      state.isRunning = false
    },
    setError(state, action: PayloadAction<string>) {
      state.error = action.payload
      state.isRunning = false
    },
    applyAgentProgress(state, action: PayloadAction<WsAgentProgress>) {
      const { agent, status, message } = action.payload
      state.agentProgress[agent] = { role: agent, status, message }
    },
    resetResearch(state) {
      state.activeSession = null
      state.agentProgress = initialAgentProgress()
      state.isRunning = false
      state.error = null
    },
  },
})

export const { startResearch, setActiveSession, setError, applyAgentProgress, resetResearch } =
  researchSlice.actions

export default researchSlice.reducer
