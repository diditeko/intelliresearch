import { Moon, Sun, Activity } from 'lucide-react'
import { Button } from '@/components/common/Button'
import { useAppDispatch, useAppSelector } from '@/store/store'
import { toggleTheme } from '@/store/slices/uiSlice'
import { useQuery } from '@tanstack/react-query'
import { healthApi } from '@/services/api'
import { cn } from '@/utils/helpers'

export function Header() {
  const dispatch = useAppDispatch()
  const theme = useAppSelector((s) => s.ui.theme)

  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: healthApi.full,
    refetchInterval: 30_000,
    retry: false,
  })

  const statusDot = {
    healthy: 'bg-green-500',
    degraded: 'bg-yellow-500',
    unhealthy: 'bg-red-500',
    unknown: 'bg-muted-foreground',
  }[health?.status ?? 'unknown']

  return (
    <header className="flex h-14 items-center justify-between border-b border-border bg-card px-6">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Activity className="h-4 w-4" />
        <span>System</span>
        <span
          className={cn('h-2 w-2 rounded-full', statusDot)}
          title={`Status: ${health?.status ?? 'unknown'}`}
        />
        {health && (
          <span className="text-xs">
            {health.agents_count} agents · v{health.version}
          </span>
        )}
      </div>

      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => dispatch(toggleTheme())}
          title="Toggle theme"
        >
          {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </Button>
      </div>
    </header>
  )
}
