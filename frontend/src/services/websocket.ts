import type { WsMessage } from '@/types'

type Listener = (msg: WsMessage) => void

class ResearchWebSocket {
  private ws: WebSocket | null = null
  private sessionId: string | null = null
  private listeners: Set<Listener> = new Set()
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private reconnectAttempts = 0
  private readonly maxReconnects = 3

  connect(sessionId: string) {
    if (this.ws && this.sessionId === sessionId) return
    this.disconnect()

    this.sessionId = sessionId
    this.reconnectAttempts = 0
    this._open()
  }

  private _open() {
    if (!this.sessionId) return

    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const host = window.location.host
    const url = `${protocol}://${host}/ws/research/${this.sessionId}`

    this.ws = new WebSocket(url)

    this.ws.onmessage = (e) => {
      try {
        const msg: WsMessage = JSON.parse(e.data)
        this.listeners.forEach((fn) => fn(msg))
      } catch {
        // ignore malformed messages
      }
    }

    this.ws.onclose = () => {
      if (this.reconnectAttempts < this.maxReconnects) {
        this.reconnectAttempts++
        this.reconnectTimer = setTimeout(() => this._open(), 2000 * this.reconnectAttempts)
      }
    }

    this.ws.onerror = () => {
      this.ws?.close()
    }
  }

  disconnect() {
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer)
    this.ws?.close()
    this.ws = null
    this.sessionId = null
    this.reconnectAttempts = 0
  }

  subscribe(fn: Listener) {
    this.listeners.add(fn)
    return () => this.listeners.delete(fn)
  }
}

export const researchSocket = new ResearchWebSocket()
