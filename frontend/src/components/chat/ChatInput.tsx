import { useState, useRef, KeyboardEvent } from 'react'
import { ArrowUp, Loader2, Sparkles } from 'lucide-react'
import { clsx } from 'clsx'

interface Props {
  onSend: (text: string) => void
  disabled?: boolean
  placeholder?: string
}

/**
 * Premium chat input — floating glass card with focus glow and morphing
 * send/stop button. Token-driven so it adapts to dark + light themes.
 */
export function ChatInput({ onSend, disabled, placeholder }: Props) {
  const [value, setValue] = useState('')
  const [focused, setFocused] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const send = () => {
    const text = value.trim()
    if (!text || disabled) return
    onSend(text)
    setValue('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
  }

  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  const onInput = () => {
    const ta = textareaRef.current
    if (!ta) return
    ta.style.height = 'auto'
    ta.style.height = Math.min(ta.scrollHeight, 220) + 'px'
  }

  const canSend = !!value.trim() && !disabled

  return (
    <div
      className={clsx(
        'relative rounded-3xl border transition-all duration-300',
        focused
          ? 'border-strong-th shadow-[var(--shadow-glow)]'
          : 'border-th shadow-[var(--shadow-sm)]',
      )}
      style={{ background: 'var(--surface-raised)' }}
    >
      {/* Top accent bar visible on focus */}
      <div
        aria-hidden
        className={clsx(
          'absolute inset-x-6 top-0 h-px transition-opacity duration-300',
          focused ? 'opacity-60' : 'opacity-0',
        )}
        style={{
          background:
            'linear-gradient(90deg, transparent, var(--accent), transparent)',
        }}
      />

      <div className="flex items-end gap-3 px-5 py-4">
        {/* Sparkle prefix */}
        <Sparkles
          className={clsx(
            'w-4 h-4 mt-1 shrink-0 transition-colors',
            focused ? 'text-accent-th' : 'text-muted-th',
          )}
        />

        <textarea
          ref={textareaRef}
          value={value}
          onChange={e => setValue(e.target.value)}
          onKeyDown={onKey}
          onInput={onInput}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          disabled={disabled}
          placeholder={placeholder ?? 'Ask anything — research, analyse, summarise…'}
          rows={1}
          className={clsx(
            'flex-1 bg-transparent text-[0.95rem] resize-none outline-none leading-relaxed',
            'min-h-[24px] max-h-[220px] text-primary-th placeholder:text-muted-th',
            disabled && 'opacity-60 cursor-not-allowed',
          )}
        />

        <button
          type="button"
          onClick={send}
          disabled={!canSend}
          aria-label={disabled ? 'Working' : 'Send message'}
          className={clsx(
            'shrink-0 w-9 h-9 rounded-2xl flex items-center justify-center transition-all duration-200',
            canSend
              ? 'btn-accent'
              : 'bg-card-th text-muted-th border border-th cursor-not-allowed',
          )}
        >
          {disabled ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <ArrowUp className="w-4 h-4" strokeWidth={2.5} />
          )}
        </button>
      </div>

      {/* Hint row */}
      <div className="flex items-center justify-between px-5 pb-3 text-xs text-muted-th">
        <span className="hidden sm:inline">
          <kbd
            className="px-1.5 py-0.5 rounded border border-th font-mono text-[0.65rem]"
            style={{ background: 'var(--surface-overlay)' }}
          >
            Enter
          </kbd>{' '}
          to send ·{' '}
          <kbd
            className="px-1.5 py-0.5 rounded border border-th font-mono text-[0.65rem]"
            style={{ background: 'var(--surface-overlay)' }}
          >
            Shift + Enter
          </kbd>{' '}
          for newline
        </span>
        <span className="ml-auto truncate max-w-[40%]">
          {value.length > 0 && `${value.length} chars`}
        </span>
      </div>
    </div>
  )
}
