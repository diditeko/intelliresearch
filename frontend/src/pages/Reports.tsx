import { useState } from 'react'
import { ReportList } from '@/components/reports/ReportList'
import { ReportViewer } from '@/components/reports/ReportViewer'
import { FileText } from 'lucide-react'

export function Reports() {
  const [selectedId, setSelectedId] = useState<string | null>(null)

  return (
    <div className="flex gap-4 h-[calc(100vh-8rem)]">
      {/* Sidebar list */}
      <div className="w-72 shrink-0 rounded-lg border border-border bg-card overflow-y-auto">
        <div className="flex items-center gap-2 px-4 py-3 border-b border-border sticky top-0 bg-card z-10">
          <FileText className="h-4 w-4 text-muted-foreground" />
          <span className="text-sm font-medium">Sessions</span>
        </div>
        <ReportList onSelect={setSelectedId} selectedId={selectedId ?? undefined} />
      </div>

      {/* Main panel */}
      <div className="flex-1 overflow-y-auto">
        {selectedId ? (
          <ReportViewer sessionId={selectedId} />
        ) : (
          <div className="flex h-full items-center justify-center text-center text-muted-foreground">
            <div>
              <FileText className="h-12 w-12 mx-auto mb-3 opacity-20" />
              <p className="text-sm">Select a session to view its report</p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
