import { useState, useRef } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { documentsApi } from '@/services/api'
import { Button } from '@/components/common/Button'
import { Badge, CardSkeleton } from '@/components/common/Loading'
import { DataTable } from '@/components/visualizations/DataTable'
import { formatFileSize } from '@/utils/helpers'
import {
  Upload, Trash2, FileText, HardDrive, Info, Loader2, CheckCircle2,
} from 'lucide-react'

export function Settings() {
  const queryClient = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [uploadMsg, setUploadMsg] = useState<string | null>(null)

  const { data: docs, isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: documentsApi.list,
  })

  const deleteMut = useMutation({
    mutationFn: documentsApi.delete,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['documents'] }),
  })

  const handleUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    setUploadProgress(0)
    setUploadMsg(null)
    try {
      const res = await documentsApi.upload(Array.from(files), setUploadProgress)
      setUploadMsg(`Uploaded ${res.uploaded} file(s). Re-run make parse-docs && make build-rag to index them.`)
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    } catch (err) {
      setUploadMsg(`Upload failed: ${err instanceof Error ? err.message : 'Unknown error'}`)
    } finally {
      setUploadProgress(null)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const docRows = (docs?.documents ?? []).map((d) => [
    d.filename,
    d.extension,
    formatFileSize(d.size_bytes),
  ])

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-xl font-semibold">Settings</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage your knowledge base documents and system configuration.
        </p>
      </div>

      {/* Document upload */}
      <div className="rounded-lg border border-border bg-card p-4 space-y-4">
        <div className="flex items-center gap-2">
          <HardDrive className="h-4 w-4 text-muted-foreground" />
          <h2 className="text-sm font-medium">Knowledge Base Documents</h2>
          {docs && <Badge variant="secondary">{docs.total} files</Badge>}
        </div>

        {/* Drop zone */}
        <div
          onClick={() => fileRef.current?.click()}
          className="flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-border p-8 cursor-pointer hover:border-primary/50 hover:bg-accent transition-colors"
        >
          <Upload className="h-8 w-8 text-muted-foreground mb-2" />
          <p className="text-sm text-muted-foreground">Click to upload documents</p>
          <p className="text-xs text-muted-foreground mt-1">PDF, CSV, XLSX, TXT, MD</p>
          <input
            ref={fileRef}
            type="file"
            multiple
            accept=".pdf,.csv,.tsv,.xlsx,.xls,.txt,.md"
            className="hidden"
            onChange={(e) => handleUpload(e.target.files)}
          />
        </div>

        {uploadProgress !== null && (
          <div className="flex items-center gap-2 text-sm">
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
            <span className="text-muted-foreground">Uploading… {uploadProgress}%</span>
          </div>
        )}

        {uploadMsg && (
          <div className="flex items-start gap-2 rounded-md border border-green-500/20 bg-green-500/5 p-3 text-xs text-green-400">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5" />
            {uploadMsg}
          </div>
        )}

        {/* Document list */}
        {isLoading ? (
          <div className="space-y-2">{Array.from({ length: 3 }).map((_, i) => <CardSkeleton key={i} />)}</div>
        ) : docs?.total === 0 ? (
          <div className="flex items-center gap-2 text-xs text-muted-foreground py-4 justify-center">
            <FileText className="h-4 w-4 opacity-30" />
            No documents uploaded yet.
          </div>
        ) : (
          <div>
            <DataTable
              headers={['Filename', 'Type', 'Size']}
              rows={docRows}
              className="text-xs"
            />
            {/* Delete buttons are shown per row via custom rendering — simplified here */}
            <div className="mt-2 space-y-1">
              {docs?.documents.map((d) => (
                <div key={d.filename} className="flex items-center justify-between text-xs px-1">
                  <span className="text-muted-foreground truncate">{d.filename}</span>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-6 w-6 text-destructive/60 hover:text-destructive"
                    onClick={() => deleteMut.mutate(d.filename)}
                    disabled={deleteMut.isPending}
                    title="Delete"
                  >
                    <Trash2 className="h-3 w-3" />
                  </Button>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex items-start gap-2 rounded-md border border-border p-3 text-xs text-muted-foreground">
          <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
          After uploading, rebuild the RAG index on the server:
          <code className="font-mono bg-muted/50 px-1 rounded">make parse-docs && make build-rag</code>
        </div>
      </div>

      {/* API info */}
      <div className="rounded-lg border border-border bg-card p-4 space-y-2">
        <h2 className="text-sm font-medium">API</h2>
        <div className="space-y-1 text-xs text-muted-foreground">
          <p>Base URL: <code className="font-mono bg-muted/50 px-1 rounded">http://localhost:8000/api/v1</code></p>
          <p>Swagger UI: <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="text-primary hover:underline">http://localhost:8000/docs</a></p>
        </div>
      </div>
    </div>
  )
}
