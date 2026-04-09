import { useState } from 'react'
import { Search, Zap } from 'lucide-react'
import { Button } from '@/components/common/Button'
import { Textarea } from '@/components/common/Input'
import { useResearch } from '@/hooks/useResearch'
import type { OutputFormat } from '@/types'

const FORMATS: OutputFormat[] = ['markdown', 'html', 'pdf', 'docx']

const EXAMPLES = [
  "What is Tesla's competitive advantage in the EV market?",
  'Analyze Amazon Web Services revenue trends 2020–2024',
  'Compare Apple vs Samsung smartphone market strategies',
  'What are the main risks in the semiconductor industry?',
]

export function ResearchForm() {
  const { run, isRunning } = useResearch()
  const [query, setQuery] = useState('')
  const [format, setFormat] = useState<OutputFormat>('markdown')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim() || query.length < 5) return
    await run({ query: query.trim(), output_format: format })
  }

  return (
    <div className="space-y-4">
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
          <Textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Enter your research question… (min 5 characters)"
            className="pl-9 min-h-[96px] text-sm"
            disabled={isRunning}
            maxLength={2000}
          />
          <span className="absolute bottom-2 right-3 text-xs text-muted-foreground">
            {query.length}/2000
          </span>
        </div>

        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">Format:</span>
            <div className="flex gap-1">
              {FORMATS.map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setFormat(f)}
                  className={`rounded px-2 py-1 text-xs font-medium transition-colors ${
                    format === f
                      ? 'bg-primary text-primary-foreground'
                      : 'border border-border text-muted-foreground hover:bg-accent'
                  }`}
                  disabled={isRunning}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>

          <Button
            type="submit"
            disabled={isRunning || query.trim().length < 5}
            className="gap-2"
          >
            {isRunning ? (
              <>
                <Zap className="h-4 w-4 animate-pulse" />
                Researching…
              </>
            ) : (
              <>
                <Zap className="h-4 w-4" />
                Run Research
              </>
            )}
          </Button>
        </div>
      </form>

      {/* Example queries */}
      <div className="space-y-1.5">
        <p className="text-xs text-muted-foreground">Try an example:</p>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              onClick={() => setQuery(ex)}
              disabled={isRunning}
              className="rounded-full border border-border px-3 py-1 text-xs text-muted-foreground hover:border-primary/50 hover:text-foreground transition-colors disabled:opacity-50"
            >
              {ex.length > 50 ? ex.slice(0, 50) + '…' : ex}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
