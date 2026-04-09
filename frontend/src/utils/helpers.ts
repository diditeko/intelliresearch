import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'
import { formatDistanceToNow, format, parseISO } from 'date-fns'
import type { SessionStatus, AgentStatus, ComponentStatus } from '@/types'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatDate(iso: string) {
  return format(parseISO(iso), 'MMM d, yyyy HH:mm')
}

export function timeAgo(iso: string) {
  return formatDistanceToNow(parseISO(iso), { addSuffix: true })
}

export function formatDuration(startIso: string, endIso: string | null) {
  if (!endIso) return '—'
  const ms = parseISO(endIso).getTime() - parseISO(startIso).getTime()
  const s = Math.round(ms / 1000)
  if (s < 60) return `${s}s`
  return `${Math.floor(s / 60)}m ${s % 60}s`
}

export function formatFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function truncate(str: string, max: number) {
  if (str.length <= max) return str
  return str.slice(0, max - 1) + '…'
}

export function statusColor(status: SessionStatus | AgentStatus | ComponentStatus): string {
  switch (status) {
    case 'completed':
    case 'healthy':
      return 'text-green-400'
    case 'running':
    case 'thinking':
    case 'acting':
      return 'text-blue-400'
    case 'failed':
    case 'unhealthy':
      return 'text-red-400'
    case 'degraded':
      return 'text-yellow-400'
    default:
      return 'text-muted-foreground'
  }
}

export function statusBadgeVariant(status: SessionStatus): 'default' | 'secondary' | 'destructive' | 'outline' {
  switch (status) {
    case 'completed': return 'default'
    case 'running': return 'secondary'
    case 'failed': return 'destructive'
    default: return 'outline'
  }
}

export function verdictColor(verdict: string): string {
  switch (verdict) {
    case 'VERIFIED': return 'text-green-400'
    case 'PARTIALLY_VERIFIED': return 'text-yellow-400'
    case 'UNVERIFIED': return 'text-orange-400'
    case 'CONTRADICTED': return 'text-red-400'
    default: return 'text-muted-foreground'
  }
}

export function confidenceLabel(score: number): string {
  if (score >= 0.8) return 'High'
  if (score >= 0.5) return 'Medium'
  return 'Low'
}

export function agentDisplayName(role: string): string {
  const map: Record<string, string> = {
    research: 'Research Agent',
    analyst: 'Analyst Agent',
    fact_checker: 'Fact-Checker Agent',
    visualizer: 'Visualizer Agent',
    writer: 'Writer Agent',
  }
  return map[role] ?? role
}

export function agentOrder(role: string): number {
  const order = ['research', 'analyst', 'fact_checker', 'visualizer', 'writer']
  return order.indexOf(role)
}
