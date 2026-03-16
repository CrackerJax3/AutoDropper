import { useState, useEffect, useRef } from 'react'
import api from '../api/client'

const LEVEL_STYLE = {
  ok: 'text-accent-green',
  warn: 'text-accent-yellow',
  error: 'text-red-400',
}

const SOURCE_COLOR = {
  SCAN: 'text-blue-400',
  DESIGN: 'text-purple-400',
  PRINTFUL: 'text-orange-400',
  ETSY: 'text-yellow-400',
  SEO: 'text-teal-400',
  PIPELINE: 'text-gray-300',
  FILTER: 'text-pink-400',
}

export default function ActivityLog() {
  const [entries, setEntries] = useState([])
  const bottomRef = useRef(null)
  const wsRef = useRef(null)

  useEffect(() => {
    // Load initial entries
    api.get('/activity-log', { params: { limit: 50 } })
      .then(({ data }) => setEntries(data))
      .catch(() => {})

    // WebSocket for real-time updates
    const wsUrl = `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/ws/activity`
    const ws = new WebSocket(wsUrl)
    wsRef.current = ws

    ws.onmessage = (e) => {
      const data = JSON.parse(e.data)
      if (data.type === 'ping') return
      if (data.source) {
        setEntries((prev) => [...prev.slice(-199), data])
      }
    }

    ws.onerror = () => {
      // Fallback to polling
      const iv = setInterval(async () => {
        try {
          const { data } = await api.get('/activity-log', { params: { limit: 50 } })
          setEntries(data)
        } catch {}
      }, 5000)
      return () => clearInterval(iv)
    }

    return () => ws.close()
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [entries])

  return (
    <div className="card flex flex-col" style={{ height: 220 }}>
      <div className="flex items-center justify-between px-4 py-2 border-b shrink-0"
           style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
        <h2 className="font-syne font-semibold text-sm">Activity Log</h2>
        <button
          onClick={() => setEntries([])}
          className="text-xs text-gray-600 hover:text-gray-400 transition-colors"
        >
          Clear
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-3 font-mono text-xs space-y-0.5">
        {entries.length === 0 && (
          <p className="text-gray-600">Waiting for activity…</p>
        )}
        {entries.map((e, i) => (
          <div key={e.id || i} className="flex gap-2 items-baseline leading-relaxed">
            <span className="text-gray-600 shrink-0">
              {e.timestamp ? new Date(e.timestamp).toLocaleTimeString() : '—'}
            </span>
            <span className={`shrink-0 ${SOURCE_COLOR[e.source] || 'text-gray-400'}`}>
              [{e.source}]
            </span>
            <span className={LEVEL_STYLE[e.level] || 'text-gray-300'}>{e.message}</span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
