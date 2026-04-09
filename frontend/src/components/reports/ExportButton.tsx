import { useState } from 'react'
import { Download, Loader2 } from 'lucide-react'
import { reportsApi } from '@/services/api'
import { Button } from '@/components/common/Button'
import type { OutputFormat } from '@/types'

const FORMATS: OutputFormat[] = ['markdown', 'html', 'pdf', 'docx']

interface Props {
  sessionId: string
}

export function ExportButton({ sessionId }: Props) {
  const [loading, setLoading] = useState(false)
  const [open, setOpen] = useState(false)

  const handleExport = async (format: OutputFormat) => {
    setOpen(false)
    setLoading(true)
    try {
      await reportsApi.export(sessionId, { format })
      // trigger download
      window.open(reportsApi.downloadUrl(sessionId), '_blank')
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="relative">
      <Button
        variant="outline"
        size="sm"
        onClick={() => setOpen(!open)}
        disabled={loading}
        className="gap-1.5 h-7 text-xs"
      >
        {loading ? <Loader2 className="h-3 w-3 animate-spin" /> : <Download className="h-3 w-3" />}
        Export
      </Button>

      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <div className="absolute right-0 top-full mt-1 z-20 w-32 rounded-md border border-border bg-card shadow-lg overflow-hidden">
            {FORMATS.map((f) => (
              <button
                key={f}
                onClick={() => handleExport(f)}
                className="flex w-full items-center px-3 py-2 text-xs text-muted-foreground hover:bg-accent hover:text-foreground transition-colors"
              >
                {f.toUpperCase()}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
