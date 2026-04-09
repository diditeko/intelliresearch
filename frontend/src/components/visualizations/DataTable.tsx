import { cn } from '@/utils/helpers'

interface Props {
  headers: string[]
  rows: (string | number)[][]
  caption?: string
  className?: string
}

export function DataTable({ headers, rows, caption, className }: Props) {
  return (
    <div className={cn('overflow-x-auto rounded-lg border border-border', className)}>
      <table className="w-full text-sm">
        {caption && (
          <caption className="px-4 py-2 text-xs text-muted-foreground text-left border-b border-border">
            {caption}
          </caption>
        )}
        <thead>
          <tr className="border-b border-border bg-muted/30">
            {headers.map((h, i) => (
              <th
                key={i}
                className="px-4 py-2 text-left text-xs font-medium text-muted-foreground whitespace-nowrap"
              >
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, ri) => (
            <tr
              key={ri}
              className="border-b border-border/50 last:border-0 hover:bg-accent/50 transition-colors"
            >
              {row.map((cell, ci) => (
                <td key={ci} className="px-4 py-2 text-xs text-muted-foreground">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && (
        <div className="py-8 text-center text-xs text-muted-foreground">No data</div>
      )}
    </div>
  )
}
