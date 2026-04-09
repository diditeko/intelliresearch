import { useState, useRef, KeyboardEvent } from 'react'
import { Send, Loader2 } from 'lucide-react'
import { clsx } from 'clsx'
import { useTheme } from '../../contexts/ThemeContext'

interface Props {
  onSend: (text: string) => void
  disabled?: boolean
  placeholder?: string
}

export function ChatInput({ onSend, disabled, placeholder }: Props) {
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const { theme } = useTheme()
  const dark = theme === 'dark'

  const send = () => {
    const text = value.trim()
    if (!text || disabled) return
    onSend(text)
    setValue('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
  }

  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
  }

  const onInput = () => {
    const ta = textareaRef.current
    if (!ta) return
    ta.style.height = 'auto'
    ta.style.height = Math.min(ta.scrollHeight, 200) + 'px'
  }

  return (
    <div className={clsx(
      'flex items-end gap-2 rounded-2xl px-4 py-3 border transition-colors',
      dark
        ? 'bg-zinc-800/80 border-zinc-700/50 focus-within:border-zinc-600'
        : 'bg-white border-slate-200 focus-within:border-slate-400 shadow-sm',
    )}>
      <textarea
        ref={textareaRef}
        value={value}
        onChange={e => setValue(e.target.value)}
        onKeyDown={onKey}
        onInput={onInput}
        disabled={disabled}
        placeholder={placeholder ?? 'Ask anything — research, analysis, or just a question…'}
        rows={1}
        className={clsx(
          'flex-1 bg-transparent text-sm resize-none outline-none leading-relaxed min-h-[24px] max-h-[200px]',
          dark ? 'text-zinc-100 placeholder-zinc-500' : 'text-slate-800 placeholder-slate-400',
          disabled && 'opacity-50 cursor-not-allowed',
        )}
      />
      <button
        onClick={send}
        disabled={disabled || !value.trim()}
        className={clsx(
          'shrink-0 w-8 h-8 rounded-xl flex items-center justify-center transition-all',
          disabled || !value.trim()
            ? dark ? 'bg-zinc-700 text-zinc-500 cursor-not-allowed' : 'bg-slate-200 text-slate-400 cursor-not-allowed'
            : 'bg-blue-600 hover:bg-blue-500 text-white',
        )}
      >
        {disabled
          ? <Loader2 className="w-4 h-4 animate-spin" />
          : <Send className="w-4 h-4" />
        }
      </button>
    </div>
  )
}
