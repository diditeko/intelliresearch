// @ts-nocheck
import { useCallback } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { researchApi } from '@/services/api'
import { useAppDispatch, useAppSelector } from '@/store/store'
import { startResearch, setActiveSession, setError } from '@/store/slices/researchSlice'
import { addToast } from '@/store/slices/uiSlice'
import type { ResearchRequest } from '@/types'

export function useResearch() {
  const dispatch = useAppDispatch()
  const queryClient = useQueryClient()
  const { isRunning, activeSession, agentProgress, error } = useAppSelector((s) => s.research)

  const run = useCallback(
    async (req: ResearchRequest) => {
      dispatch(startResearch())
      try {
        const session = await researchApi.run(req)
        dispatch(setActiveSession(session))
        queryClient.invalidateQueries({ queryKey: ['sessions'] })
        dispatch(
          addToast({
            title: 'Research complete',
            description: `"${session.query.slice(0, 60)}…" finished successfully.`,
            variant: 'default',
          })
        )
        return session
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Research failed'
        dispatch(setError(msg))
        dispatch(addToast({ title: 'Research failed', description: msg, variant: 'destructive' }))
        return null
      }
    },
    [dispatch, queryClient]
  )

  const retry = useCallback(
    async (sessionId: string) => {
      dispatch(startResearch())
      try {
        const session = await researchApi.retrySession(sessionId)
        dispatch(setActiveSession(session))
        queryClient.invalidateQueries({ queryKey: ['sessions'] })
        return session
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Retry failed'
        dispatch(setError(msg))
        dispatch(addToast({ title: 'Retry failed', description: msg, variant: 'destructive' }))
        return null
      }
    },
    [dispatch, queryClient]
  )

  return { run, retry, isRunning, activeSession, agentProgress, error }
}
