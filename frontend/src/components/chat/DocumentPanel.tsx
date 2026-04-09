import { useCallback, useEffect, useRef, useState } from 'react'
import { Upload, X, CheckCircle2, AlertCircle, Loader2, Trash2 } from 'lucide-react'
import { clsx } from 'clsx'
import { useTheme } from '../../contexts/ThemeContext'
import {
  uploadDocuments, listDocuments, getIngestStatus, deleteDocument,
  type DocumentInfo, type IngestStatus,
} from '../../services/documentApi'

interface Props {
  onClose: () => void
}

const EXT_ICON: Record<string, string> = {
  '.pdf': '📄', '.csv': '📊', '.xlsx': '📊', '.tsv': '📊',
  '.txt': '📝', '.md': '📝',
}

function fmt(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function DocumentPanel({ onClose }: Props) {
  const { theme } = useTheme()
  const dark = theme === 'dark'
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [docs, setDocs] = useState<DocumentInfo[]>([])
  const [statuses, setStatuses] = useState<Record<string, IngestStatus>>({})
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const refresh = useCallback(async () => {
    const [docList, statusList] = await Promise.all([listDocuments(), getIngestStatus()])
    setDocs(docList)
    const map: Record<string, IngestStatus> = {}
    statusList.forEach(s => { map[s.filename] = s })
    setStatuses(map)
  }, [])

  useEffect(() => {
    refresh()
    pollRef.current = setInterval(refresh, 3000)
    return () => { if (pollRef.current) clearInterval(pollRef.current) }
  }, [refresh])

  const handleFiles = useCallback(async (files: FileList | null) => {
    if (!files || files.length === 0) return
    const arr = Array.from(files)
    setUploading(true)
    setError(null)
    try {
      await uploadDocuments(arr)
      await refresh()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }, [refresh])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    handleFiles(e.dataTransfer.files)
  }, [handleFiles])

  const handleDelete = useCallback(async (filename: string) => {
    await deleteDocument(filename)
    await refresh()
  }, [refresh])

  const getStatus = (filename: string): IngestStatus | undefined => statuses[filename]

  return (
    <div className={clsx(
      'flex flex-col h-full w-72 border-l transition-colors duration-200',
      dark ? 'bg-zinc-900 border-zinc-800' : 'bg-slate-50 border-slate-200',
    )}>
      {/* Header */}
      <div className={clsx('flex items-center justify-between px-4 py-3 border-b', dark ? 'border-zinc-800' : 'border-slate-200')}>
        <span className={clsx('text-sm font-semibold', dark ? 'text-zinc-100' : 'text-slate-800')}>Documents</span>
        <button
          onClick={onClose}
          className={clsx('p-1 rounded transition-colors', dark ? 'hover:bg-zinc-800 text-zinc-500 hover:text-zinc-300' : 'hover:bg-slate-200 text-slate-400 hover:text-slate-600')}
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Drop zone */}
      <div className="px-3 pt-3">
        <div
          className={clsx(
            'border-2 border-dashed rounded-xl px-4 py-5 text-center cursor-pointer transition-colors',
            dragging
              ? 'border-purple-500 bg-purple-500/10'
              : dark
                ? 'border-zinc-700 hover:border-zinc-500 hover:bg-zinc-800/40'
                : 'border-slate-300 hover:border-slate-400 hover:bg-slate-100',
          )}
          onDragOver={e => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
        >
          {uploading ? (
            <div className="flex flex-col items-center gap-1.5">
              <Loader2 className="w-6 h-6 text-purple-400 animate-spin" />
              <span className={clsx('text-xs', dark ? 'text-zinc-400' : 'text-slate-500')}>Uploading…</span>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-1.5">
              <Upload className={clsx('w-6 h-6', dark ? 'text-zinc-500' : 'text-slate-400')} />
              <span className={clsx('text-xs', dark ? 'text-zinc-400' : 'text-slate-500')}>
                Drop files here or <span className="text-purple-500">browse</span>
              </span>
              <span className={clsx('text-[10px]', dark ? 'text-zinc-600' : 'text-slate-400')}>PDF · CSV · XLSX · TXT · MD</span>
            </div>
          )}
        </div>
        <input ref={fileInputRef} type="file" multiple accept=".pdf,.csv,.tsv,.xlsx,.txt,.md" className="hidden" onChange={e => handleFiles(e.target.files)} />
        {error && <p className="text-xs text-red-400 mt-2 px-1">{error}</p>}
      </div>

      {/* Document list */}
      <div className="flex-1 overflow-y-auto mt-3 px-3 pb-3 space-y-1.5">
        {docs.length === 0 && !uploading && (
          <p className={clsx('text-xs text-center py-4', dark ? 'text-zinc-600' : 'text-slate-400')}>No documents yet</p>
        )}
        {docs.map(doc => {
          const s = getStatus(doc.filename)
          return (
            <div
              key={doc.filename}
              className={clsx('flex items-start gap-2 rounded-lg px-3 py-2.5 group', dark ? 'bg-zinc-800/50' : 'bg-white border border-slate-200')}
            >
              <span className="text-base mt-0.5 shrink-0">{EXT_ICON[doc.extension] ?? '📎'}</span>
              <div className="flex-1 min-w-0">
                <p className={clsx('text-xs font-medium truncate', dark ? 'text-zinc-200' : 'text-slate-700')}>{doc.filename}</p>
                <div className="flex items-center gap-1.5 mt-0.5">
                  <span className={clsx('text-[10px]', dark ? 'text-zinc-600' : 'text-slate-400')}>{doc.size_kb} KB</span>
                  <StatusBadge status={s} />
                </div>
              </div>
              <button
                onClick={() => handleDelete(doc.filename)}
                className={clsx('p-1 rounded opacity-0 group-hover:opacity-100 transition-all shrink-0', dark ? 'hover:bg-zinc-700 text-zinc-500 hover:text-red-400' : 'hover:bg-slate-100 text-slate-400 hover:text-red-400')}
                title="Delete"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          )
        })}
      </div>

      {/* Footer */}
      <div className={clsx('px-4 py-2.5 border-t', dark ? 'border-zinc-800' : 'border-slate-200')}>
        <p className={clsx('text-[10px] text-center', dark ? 'text-zinc-600' : 'text-slate-400')}>
          Uploaded files are indexed automatically into RAG
        </p>
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status?: IngestStatus }) {
  if (!status) return null
  if (status.status === 'indexing') {
    return (
      <span className="flex items-center gap-1 text-[10px] text-yellow-400">
        <Loader2 className="w-2.5 h-2.5 animate-spin" />
        Indexing…
      </span>
    )
  }
  if (status.status === 'ok') {
    return (
      <span className="flex items-center gap-1 text-[10px] text-green-400">
        <CheckCircle2 className="w-2.5 h-2.5" />
        {status.chunks} chunks
      </span>
    )
  }
  return (
    <span className="flex items-center gap-1 text-[10px] text-red-400" title={status.error}>
      <AlertCircle className="w-2.5 h-2.5" />
      Error
    </span>
  )
}
