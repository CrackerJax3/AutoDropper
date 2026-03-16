import { useState, useEffect, useCallback, useRef } from 'react'
import api from '../api/client'

export function usePipeline() {
  const [status, setStatus] = useState(null)
  const [isRunning, setIsRunning] = useState(false)
  const intervalRef = useRef(null)

  const fetchStatus = useCallback(async () => {
    try {
      const { data } = await api.get('/pipeline/status')
      setStatus(data)
      setIsRunning(data?.status === 'running')
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    fetchStatus()
    intervalRef.current = setInterval(fetchStatus, 5000)
    return () => clearInterval(intervalRef.current)
  }, [fetchStatus])

  const runPipeline = useCallback(async (mode = 'auto') => {
    try {
      await api.post('/pipeline/run', { mode })
      setIsRunning(true)
      fetchStatus()
    } catch (err) {
      console.error('Failed to start pipeline:', err)
    }
  }, [fetchStatus])

  return { status, isRunning, runPipeline, refresh: fetchStatus }
}
