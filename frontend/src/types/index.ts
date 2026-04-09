// ─── Research ────────────────────────────────────────────────────────────────

export type OutputFormat = 'markdown' | 'html' | 'pdf' | 'docx'
export type SessionStatus = 'running' | 'completed' | 'failed'
export type AgentStatus = 'idle' | 'thinking' | 'acting' | 'completed' | 'failed'

export interface ResearchSource {
  content: string
  title: string
  url: string
  source_type: 'web' | 'knowledge_base'
  relevance_score: number
  credibility_score: number
}

export interface ResearchResult {
  query: string
  synthesis: string
  key_finding: string[]
  confidence_score: number
  sources: ResearchSource[]
  timestamp: string
}

export interface AnalysisResult {
  analysis_type: string
  patterns: string[]
  trends: string[]
  insights: string[]
  recommendations: string[]
  confidence_score: number
  timestamp: string
}

export interface Claim {
  claim: string
  verdict: 'VERIFIED' | 'PARTIALLY_VERIFIED' | 'UNVERIFIED' | 'CONTRADICTED'
  confidence: number
  explanation: string
}

export interface FactCheckResult {
  overall_accuracy: number
  verdict: 'pass' | 'fail'
  claims: Claim[]
  flagged_issues: string[]
  assessment: string
  metadata: {
    total_claims: number
    verified_count: number
    contradicted_count: number
  }
}

export interface ChartData {
  title: string
  chart_type: 'bar' | 'hbar' | 'line' | 'pie' | 'scatter' | 'area'
  path: string
  data: Record<string, unknown>
}

export interface VisualizationResult {
  charts: ChartData[]
  narratives: string[]
  output_paths: string[]
  metadata: {
    datasets_found: number
    charts_created: number
    library: string
  }
}

export interface ReportSection {
  title: string
  content: string
}

export interface Report {
  id: string
  session_id: string
  title: string
  outline: string[]
  sections: ReportSection[]
  executive_summary: string
  conclusion: string
  full_report: string
  output_format: OutputFormat
  word_count: number
  sections_count: number
  preview: string
  created_at: string
  file_path: string | null
}

export interface ResearchSession {
  id: string
  query: string
  status: SessionStatus
  output_format: OutputFormat
  created_at: string
  completed_at: string | null
  retry_count: number
  research_result: ResearchResult | null
  analysis_result: AnalysisResult | null
  fact_check_result: FactCheckResult | null
  visualizations: VisualizationResult[] | null
  report: Report | null
}

export interface SessionListItem {
  id: string
  query: string
  status: SessionStatus
  output_format: OutputFormat
  created_at: string
  completed_at: string | null
}

export interface PaginatedSessions {
  total: number
  page: number
  page_size: number
  items: SessionListItem[]
}

export interface PaginatedReports {
  total: number
  page: number
  page_size: number
  items: Report[]
}

// ─── Agents ──────────────────────────────────────────────────────────────────

export type AgentRole = 'research' | 'analyst' | 'writer' | 'fact_checker' | 'visualizer'

export interface AgentInfo {
  name: string
  role: AgentRole
  status: AgentStatus
  current_task: string | null
  tasks_completed: number
  success_rate: string
}

// ─── Documents ───────────────────────────────────────────────────────────────

export interface DocumentInfo {
  filename: string
  path: string
  extension: string
  size_bytes: number
  size_kb: number
}

export interface DocumentsResponse {
  total: number
  documents: DocumentInfo[]
}

export interface UploadResult {
  filename: string
  path: string
  size_bytes: number
  checksum_sha256: string
  status: string
}

export interface UploadResponse {
  uploaded: number
  total: number
  results: UploadResult[]
  note: string
}

// ─── Health ──────────────────────────────────────────────────────────────────

export type ComponentStatus = 'healthy' | 'degraded' | 'unhealthy' | 'unknown'

export interface HealthComponent {
  name: string
  status: ComponentStatus
  detail: string
}

export interface HealthResponse {
  status: ComponentStatus
  version: string
  agents_count: number
  timestamp: string
  components: HealthComponent[]
}

// ─── WebSocket messages ───────────────────────────────────────────────────────

export interface WsAgentProgress {
  type: 'agent_progress'
  session_id: string
  agent: AgentRole
  status: AgentStatus
  message: string
  data: Record<string, unknown>
}

export interface WsWorkflowCompleted {
  type: 'workflow_completed'
  session_id: string
  report_preview: string
}

export interface WsWorkflowError {
  type: 'workflow_error'
  session_id: string
  error: string
}

export type WsMessage = WsAgentProgress | WsWorkflowCompleted | WsWorkflowError

// ─── API ─────────────────────────────────────────────────────────────────────

export interface ApiError {
  error: string
  detail: string
}

export interface ResearchRequest {
  query: string
  output_format?: OutputFormat
  config?: Record<string, unknown>
}

export interface ExportRequest {
  format: OutputFormat
  filename?: string
}

export interface ExportResponse {
  status: string
  session_id: string
  format: OutputFormat
  file_path: string
  download_url: string
}
