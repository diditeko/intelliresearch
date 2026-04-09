import { useEffect } from 'react'
import { researchSocket } from '@/services/websocket'
import { useAppDispatch } from '@/store/store'
import { applyAgentProgress, setActiveSession } from '@/store/slices/researchSlice'
import { addToast } from '@/store/slices/uiSlice'
import { researchApi } from '@/services/api'
import type { WsMessage } from '@/types'

export function useWebSocket(sessionId: string | null) {
  const dispatch = useAppDispatch()

  useEffect(() => {
    if (!sessionId) return

    researchSocket.connect(sessionId)

    const unsub = researchSocket.subscribe(async (msg: WsMessage) => {
      if (msg.type === 'agent_progress') {
        dispatch(applyAgentProgress(msg))
      } else if (msg.type === 'workflow_completed') {
        try {
          const session = await researchApi.getSession(msg.session_id)
          dispatch(setActiveSession(session))
        } catch {
          // session will be shown from poll
        }
      } else if (msg.type === 'workflow_error') {
        dispatch(
          addToast({
            title: 'Workflow error',
            description: msg.error,
            variant: 'destructive',
          })
        )
      }
    })

    return () => {
      unsub()
      researchSocket.disconnect()
    }
  }, [sessionId, dispatch])
}
