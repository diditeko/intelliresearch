import { forwardRef, HTMLAttributes } from 'react'
import { clsx } from 'clsx'

interface SurfaceCardProps extends HTMLAttributes<HTMLDivElement> {
  /** Visual elevation tier — higher tiers have stronger borders/shadows. */
  tier?: 'flat' | 'raised' | 'elevated'
  /** Adds a subtle accent ring on hover (used for interactive cards). */
  interactive?: boolean
}

/**
 * Layered surface primitive used across the chat UI.
 *
 * Replaces ad-hoc `bg-zinc-800/50 border border-zinc-700` patterns with
 * theme-aware tokens defined in `index.css`. Three tiers map to the
 * `--surface-base / --surface-raised / --surface-overlay` token trio.
 */
export const SurfaceCard = forwardRef<HTMLDivElement, SurfaceCardProps>(
  ({ tier = 'raised', interactive, className, children, ...rest }, ref) => {
    return (
      <div
        ref={ref}
        className={clsx(
          'relative rounded-2xl border transition-all duration-200',
          tier === 'flat' && 'bg-app border-th',
          tier === 'raised' && 'bg-card-th border-th shadow-[var(--shadow-sm)]',
          tier === 'elevated' && 'bg-overlay-th border-strong-th shadow-[var(--shadow-md)]',
          interactive && 'hover:border-strong-th hover:shadow-[var(--shadow-md)] cursor-pointer',
          className,
        )}
        {...rest}
      >
        {children}
      </div>
    )
  },
)

SurfaceCard.displayName = 'SurfaceCard'
