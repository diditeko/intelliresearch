import type { WsServerMsg } from '../types/chat'

type Listener = (msg: WsServerMsg) => void

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const WS_URL = (import.meta as any).env?.VITE_WS_URL ?? `ws://${window.location.host}/api/v1/chat/ws`
const RECONNECT_DELAY = 2000
const MAX_RECONNECTS = 5

class ChatSocketService {
  private ws: WebSocket | null = null
  private listeners: Set<Listener> = new Set()
  private reconnects = 0
  private shouldReconnect = false
  private sendQueue: string[] = []

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return
    this.shouldReconnect = true
    this._open()
  }

  disconnect() {
    this.shouldReconnect = false
    this.ws?.close()
    this.ws = null
  }

  send(payload: object) {
    const text = JSON.stringify(payload)
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(text)
    } else {
      this.sendQueue.push(text)
      this.connect()
    }
  }

  subscribe(fn: Listener) {
    this.listeners.add(fn)
    return () => this.listeners.delete(fn)
  }

  get connected() {
    return this.ws?.readyState === WebSocket.OPEN
  }

  private _open() {
    try {
      this.ws = new WebSocket(WS_URL)

      this.ws.onopen = () => {
        this.reconnects = 0
        // flush queued messages
        while (this.sendQueue.length) {
          this.ws!.send(this.sendQueue.shift()!)
        }
      }

      this.ws.onmessage = (ev) => {
        try {
          const msg: WsServerMsg = JSON.parse(ev.data)
          this.listeners.forEach((fn) => fn(msg))
        } catch {/* ignore malformed */ }
      }

      this.ws.onclose = () => {
        if (this.shouldReconnect && this.reconnects < MAX_RECONNECTS) {
          this.reconnects++
          setTimeout(() => this._open(), RECONNECT_DELAY * this.reconnects)
        }
      }

      this.ws.onerror = () => this.ws?.close()
    } catch {/* browser may block on insecure ws */ }
  }
}

export const chatSocket = new ChatSocketService()
