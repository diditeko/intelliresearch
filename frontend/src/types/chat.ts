export type Intent = 'simple' | 'meta' | 'document' | 'complex' | 'research'

export type AgentName = 'research' | 'analyst' | 'fact_checker' | 'visualizer' | 'writer'
export type AgentStatus = 'waiting' | 'running' | 'done' | 'failed'

export interface AgentCard {
  name: AgentName
  label: string
  emoji: string
  status: AgentStatus
  error?: string
  startedAt?: number
  completedAt?: number
}

export interface Source {
  title: string
  url?: string
  source_type: 'web' | 'knowledge_base'
  relevance_score?: number
  content?: string
  /** When multiple chunks come from the same file, count is the number of chunks merged. */
  chunk_count?: number
}

export interface ResearchReport {
  title?: string
  executive_summary?: string
  full_report?: string
  conclusion?: string
  sections?: { title: string; content: string }[]
}

export interface ResearchResultData {
  synthesis?: string
  key_finding?: string[]
  confidence_score?: number
  sources?: Source[]
}

export interface AnalysisData {
  analysis_type?: string
  patterns?: string[]
  trends?: string[]
  insights?: string[]
  recommendations?: string[]
  confidence_score?: number
}

export interface FactCheckData {
  overall_accuracy?: number
  assessment?: string
  claims?: { claim: string; verdict: string; confidence?: number }[]
  flagged_issues?: string[]
}

export interface CostSummary {
  total_cost_usd: number
  total_tokens: number
  total_input_tokens: number
  total_output_tokens: number
  num_calls: number
}

// ─── WS message types server → client ────────────────────────────────────────

export type WsServerMsg =
  | { type: 'intent';       intent: Intent;     session_id: string }
  | { type: 'thinking' }
  | { type: 'agent_start';  agent: AgentName;   label: string; session_id: string }
  | { type: 'agent_done';   agent: AgentName;   session_id: string }
  | { type: 'agent_failed'; agent: AgentName;   error: string; session_id: string }
  | { type: 'reply';        content: string;    sources?: Source[]; session_id?: string }
  | { type: 'result';       session_id: string; status: string;
      report: ResearchReport; research: ResearchResultData;
      analysis: AnalysisData; fact_check: FactCheckData;
      cost_summary: CostSummary }
  | { type: 'error';        content: string;    session_id?: string }

// ─── Chat message (UI) ───────────────────────────────────────────────────────

export type MessageRole = 'user' | 'assistant'

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  timestamp: Date
  intent?: Intent
  agents?: AgentCard[]
  sources?: Source[]
  result?: {
    report: ResearchReport
    research: ResearchResultData
    analysis: AnalysisData
    fact_check: FactCheckData
    cost_summary: CostSummary
  }
  thinking?: boolean
  error?: string
}

export interface ChatSession {
  id: string
  title: string
  createdAt: Date
  messages: ChatMessage[]
}
