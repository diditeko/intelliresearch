const BASE = '/api/v1'

export interface UploadedFile {
  filename: string
  original_filename: string
  size_bytes: number
  status: 'uploaded' | 'rejected' | 'error'
  reason?: string
}

export interface UploadResult {
  uploaded: number
  total: number
  results: UploadedFile[]
}

export interface DocumentInfo {
  filename: string
  extension: string
  size_kb: number
}

export interface IngestStatus {
  filename: string
  status: 'indexing' | 'ok' | 'error'
  chunks?: number
  error?: string
  started_at?: string
  finished_at?: string
}

export async function uploadDocuments(files: File[]): Promise<UploadResult> {
  const form = new FormData()
  files.forEach(f => form.append('files', f))
  const res = await fetch(`${BASE}/documents/upload`, { method: 'POST', body: form })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err?.detail?.message ?? err?.detail ?? `Upload failed (${res.status})`)
  }
  return res.json()
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  const res = await fetch(`${BASE}/documents`)
  if (!res.ok) return []
  const data = await res.json()
  return data.documents ?? []
}

export async function getIngestStatus(): Promise<IngestStatus[]> {
  const res = await fetch(`${BASE}/documents/status`)
  if (!res.ok) return []
  const data = await res.json()
  return data.statuses ?? []
}

export async function deleteDocument(filename: string): Promise<void> {
  await fetch(`${BASE}/documents/${encodeURIComponent(filename)}`, { method: 'DELETE' })
}
