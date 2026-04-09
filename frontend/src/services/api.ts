import axios from 'axios'
import type {
  ResearchSession,
  PaginatedSessions,
  PaginatedReports,
  Report,
  AgentInfo,
  DocumentsResponse,
  UploadResponse,
  HealthResponse,
  ResearchRequest,
  ExportRequest,
  ExportResponse,
  SessionStatus,
  OutputFormat,
} from '@/types'

const BASE = '/api/v1'

export const http = axios.create({
  baseURL: BASE,
  headers: { 'Content-Type': 'application/json' },
})

http.interceptors.response.use(
  (res) => res,
  (err) => {
    const detail = err.response?.data?.detail ?? err.message
    return Promise.reject(new Error(detail))
  }
)

// ─── Health ──────────────────────────────────────────────────────────────────

export const healthApi = {
  ping: () => http.get<{ status: string; timestamp: string }>('/health/ping').then((r) => r.data),
  full: () => http.get<HealthResponse>('/health').then((r) => r.data),
}

// ─── Research ────────────────────────────────────────────────────────────────

export const researchApi = {
  run: (body: ResearchRequest) =>
    http.post<ResearchSession>('/research', body).then((r) => r.data),

  listSessions: (params: {
    status?: SessionStatus
    page?: number
    page_size?: number
  }) => http.get<PaginatedSessions>('/research/sessions', { params }).then((r) => r.data),

  getSession: (id: string) =>
    http.get<ResearchSession>(`/research/sessions/${id}`).then((r) => r.data),

  deleteSession: (id: string) =>
    http.delete(`/research/sessions/${id}`).then((r) => r.data),

  retrySession: (id: string) =>
    http.post<ResearchSession>(`/research/sessions/${id}/retry`).then((r) => r.data),

  runSingleAgent: (agentName: string, body: { query: string; context?: Record<string, unknown> }) =>
    http.post<{ status: string; agent: string; result: unknown }>(
      `/research/single/${agentName}`,
      body
    ).then((r) => r.data),
}

// ─── Reports ─────────────────────────────────────────────────────────────────

export const reportsApi = {
  list: (params: { output_format?: OutputFormat; page?: number; page_size?: number }) =>
    http.get<PaginatedReports>('/reports', { params }).then((r) => r.data),

  get: (sessionId: string) =>
    http.get<Report>(`/reports/${sessionId}`).then((r) => r.data),

  getText: (sessionId: string) =>
    http.get<string>(`/reports/${sessionId}/text`, {
      headers: { Accept: 'text/plain' },
      responseType: 'text',
    }).then((r) => r.data),

  export: (sessionId: string, body: ExportRequest) =>
    http.post<ExportResponse>(`/reports/${sessionId}/export`, body).then((r) => r.data),

  downloadUrl: (sessionId: string) => `${BASE}/reports/${sessionId}/download`,
}

// ─── Documents ───────────────────────────────────────────────────────────────

export const documentsApi = {
  list: () => http.get<DocumentsResponse>('/documents').then((r) => r.data),

  upload: (files: File[], onProgress?: (pct: number) => void) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    return http
      .post<UploadResponse>('/documents/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (e) => {
          if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total))
        },
      })
      .then((r) => r.data)
  },

  delete: (filename: string) =>
    http.delete(`/documents/${encodeURIComponent(filename)}`).then((r) => r.data),
}

// ─── Agents ──────────────────────────────────────────────────────────────────

export const agentsApi = {
  list: () => http.get<AgentInfo[]>('/agents').then((r) => r.data),
  get: (name: string) => http.get<AgentInfo>(`/agents/${name}`).then((r) => r.data),
}
