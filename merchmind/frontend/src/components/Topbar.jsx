import { useState } from 'react'
import { usePipeline } from '../hooks/usePipeline'
import api from '../api/client'

const MODES = ['Auto', 'Manual', 'Scheduled']

export default function Topbar({ mode, onModeChange }) {
  const { isRunning, runPipeline } = usePipeline()
  const [loading, setLoading] = useState(false)

  const handleModeChange = async (newMode) => {
    const lower = newMode.toLowerCase()
    onModeChange(lower)
    try {
      await api.post('/settings', { pipeline_mode: lower })
    } catch {}
  }

  const handleRun = async () => {
    setLoading(true)
    await runPipeline(mode)
    setLoading(false)
  }

  return (
    <header className="flex items-center justify-between px-6 py-4 border-b"
            style={{ borderColor: 'rgba(255,255,255,0.07)', background: '#111114' }}>
      {/* Logo */}
      <div className="flex items-center gap-3">
        <h1 className="font-syne font-bold text-xl tracking-tight">
          Merch<span style={{ color: '#ff5c35' }}>Mind</span>
        </h1>
        <span className={`flex items-center gap-1.5 text-xs font-mono px-2 py-1 rounded-full border
          ${isRunning
            ? 'border-accent-green text-accent-green'
            : 'border-gray-600 text-gray-500'}`}>
          <span className={`w-1.5 h-1.5 rounded-full ${isRunning ? 'bg-accent-green pulse-dot' : 'bg-gray-600'}`} />
          {isRunning ? 'RUNNING' : 'IDLE'}
        </span>
      </div>

      {/* Controls */}
      <div className="flex items-center gap-3">
        {/* Mode toggle */}
        <div className="flex rounded-lg overflow-hidden border" style={{ borderColor: 'rgba(255,255,255,0.1)' }}>
          {MODES.map((m) => (
            <button
              key={m}
              onClick={() => handleModeChange(m)}
              className={`px-3 py-1.5 text-xs font-medium transition-all
                ${mode === m.toLowerCase()
                  ? 'text-white'
                  : 'text-gray-500 hover:text-gray-300'}`}
              style={{
                background: mode === m.toLowerCase() ? '#ff5c35' : 'transparent',
              }}
            >
              {m}
            </button>
          ))}
        </div>

        {/* Run button */}
        <button
          onClick={handleRun}
          disabled={isRunning || loading}
          className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all
            disabled:opacity-50 disabled:cursor-not-allowed"
          style={{ background: '#ff5c35', color: 'white' }}
        >
          {isRunning || loading ? (
            <>
              <span className="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" />
              Running…
            </>
          ) : (
            <>▶ Run Pipeline</>
          )}
        </button>
      </div>
    </header>
  )
}
