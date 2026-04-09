import { Moon, Sun, Activity, Sparkles } from 'lucide-react'
import { useAppDispatch, useAppSelector } from '@/store/store'
import { toggleTheme } from '@/store/slices/uiSlice'
import { useQuery } from '@tanstack/react-query'
import { healthApi } from '@/services/api'
import { clsx } from 'clsx'

/**
 * Frosted glass top bar.
 *
 * Token-driven so it adapts to light + dark themes via CSS variables defined
 * in `index.css`. Replaces ad-hoc zinc/slate colors with the new design system.
 */
export function Header() {
  const dispatch = useAppDispatch()
  const theme = useAppSelector((s) => s.ui.theme)

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: healthApi.full,
    refetchInterval: 30_000,
    retry: false,
  })

  const status = health?.status ?? 'unknown'
  const statusVar = {
    healthy: 'var(--success)',
    degraded: 'var(--warning)',
    unhealthy: 'var(--danger)',
    unknown: 'var(--text-faint)',
  }[status]

  return (
    <header
      className="glass sticky top-0 z-30 flex h-16 items-center justify-between px-6 border-b border-th"
      style={{ backdropFilter: 'saturate(140%) blur(18px)' }}
    >
      {/* Brand */}
      <div className="flex items-center gap-3">
        <div
          className="w-8 h-8 rounded-xl flex items-center justify-center shadow-[var(--shadow-sm)]"
          style={{
            background:
              'radial-gradient(circle at 30% 20%, var(--accent-strong), var(--accent) 60%, var(--surface-overlay) 100%)',
          }}
          aria-hidden
        >
          <Sparkles className="w-4 h-4 text-[color:var(--accent-fg)]" strokeWidth={2.5} />
        </div>
        <div className="flex flex-col leading-tight">
          <span className="font-display text-[1.05rem] tracking-tight text-primary-th">
            IntelliResearch
          </span>
          <span className="text-[0.65rem] uppercase tracking-[0.14em] text-muted-th">
            Multi-agent intelligence
          </span>
        </div>
      </div>

      {/* Right cluster */}
      <div className="flex items-center gap-3">
        {/* Health pill */}
        <div className="pill" title={`System status: ${status}`}>
          <Activity className="w-3 h-3" />
          <span
            className="w-1.5 h-1.5 rounded-full"
            style={{ background: statusVar, boxShadow: `0 0 0 2px color-mix(in oklch, ${statusVar} 25%, transparent)` }}
          />
          <span className="hidden sm:inline">
            {health ? `${health.agents_count} agents · v${health.version}` : 'connecting…'}
          </span>
        </div>

        {/* Theme toggle */}
        <button
          type="button"
          onClick={() => dispatch(toggleTheme())}
          aria-label="Toggle theme"
          title="Toggle theme"
          className={clsx(
            'w-9 h-9 rounded-2xl flex items-center justify-center border border-th transition-all duration-200',
            'bg-card-th hover:border-strong-th hover:shadow-[var(--shadow-sm)]',
          )}
        >
          {theme === 'dark' ? (
            <Sun className="w-4 h-4 text-accent-th" />
          ) : (
            <Moon className="w-4 h-4 text-accent-th" />
          )}
        </button>
      </div>
    </header>
  )
}
