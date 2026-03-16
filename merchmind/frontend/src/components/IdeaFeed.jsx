import { useState, useEffect, useCallback } from 'react'
import api from '../api/client'

const SOURCE_COLORS = {
  reddit: { bg: 'bg-orange-500/20', text: 'text-orange-400', label: 'Reddit' },
  twitter: { bg: 'bg-sky-500/20', text: 'text-sky-400', label: 'X' },
  google: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: 'Google' },
  tiktok: { bg: 'bg-pink-500/20', text: 'text-pink-400', label: 'TikTok' },
}

const FILTERS = ['All', 'Reddit', 'X', 'Google', 'TikTok']

function ScoreBar({ score }) {
  const color = score >= 7.5 ? '#5de0a0' : score >= 5 ? '#ffb84d' : '#ef4444'
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1 rounded-full bg-bg-tertiary overflow-hidden">
        <div className="h-full rounded-full transition-all"
             style={{ width: `${(score / 10) * 100}%`, background: color }} />
      </div>
      <span className="text-xs font-mono" style={{ color }}>{score?.toFixed(1)}</span>
    </div>
  )
}

export default function IdeaFeed() {
  const [ideas, setIdeas] = useState([])
  const [filter, setFilter] = useState('All')
  const [loading, setLoading] = useState(true)
  const [actioning, setActioning] = useState({})

  const fetchIdeas = useCallback(async () => {
    try {
      const { data } = await api.get('/ideas', { params: { status: 'new', limit: 30 } })
      setIdeas(data.items || [])
    } catch {}
    setLoading(false)
  }, [])

  useEffect(() => {
    fetchIdeas()
    const iv = setInterval(fetchIdeas, 30000)
    return () => clearInterval(iv)
  }, [fetchIdeas])

  const handleApprove = async (id) => {
    setActioning((a) => ({ ...a, [id]: 'approving' }))
    try {
      await api.post(`/ideas/${id}/approve`)
      setIdeas((prev) => prev.filter((i) => i.id !== id))
    } catch {}
    setActioning((a) => ({ ...a, [id]: null }))
  }

  const handleSkip = async (id) => {
    setActioning((a) => ({ ...a, [id]: 'skipping' }))
    try {
      await api.post(`/ideas/${id}/skip`)
      setIdeas((prev) => prev.filter((i) => i.id !== id))
    } catch {}
    setActioning((a) => ({ ...a, [id]: null }))
  }

  const filtered = filter === 'All'
    ? ideas
    : ideas.filter((i) => i.source === filter.toLowerCase())

  return (
    <div className="card flex flex-col h-full">
      <div className="flex items-center justify-between p-4 border-b"
           style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
        <h2 className="font-syne font-semibold text-sm">Idea Feed</h2>
        <span className="text-xs font-mono text-gray-500">{filtered.length} new</span>
      </div>

      {/* Filter pills */}
      <div className="flex gap-1.5 p-3 border-b" style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-2.5 py-1 rounded-md text-xs font-medium transition-all
              ${filter === f ? 'bg-accent-orange text-white' : 'bg-bg-tertiary text-gray-400 hover:text-white'}`}
          >
            {f}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto divide-y" style={{ borderColor: 'rgba(255,255,255,0.05)' }}>
        {loading && (
          <div className="p-6 text-center text-sm text-gray-500">Loading ideas…</div>
        )}
        {!loading && filtered.length === 0 && (
          <div className="p-6 text-center text-sm text-gray-500">No new ideas. Run the pipeline to scan trends.</div>
        )}
        {filtered.map((idea) => {
          const src = SOURCE_COLORS[idea.source] || SOURCE_COLORS.google
          const busy = actioning[idea.id]
          return (
            <div key={idea.id} className="p-3 hover:bg-bg-tertiary/50 transition-all">
              <div className="flex items-start gap-2 mb-1.5">
                <span className={`text-xs px-1.5 py-0.5 rounded font-mono shrink-0 ${src.bg} ${src.text}`}>
                  {src.label}
                </span>
                <p className="text-sm text-gray-200 leading-snug line-clamp-2">{idea.raw_title}</p>
              </div>
              <ScoreBar score={idea.score || 0} />
              <div className="flex items-center justify-between mt-2">
                <div className="flex gap-2 text-xs text-gray-500">
                  <span className="capitalize">{idea.merch_type || 'shirt'}</span>
                  {idea.trademark_risk && idea.trademark_risk !== 'none' && (
                    <span className="text-yellow-500">⚠ {idea.trademark_risk} risk</span>
                  )}
                </div>
                <div className="flex gap-1.5">
                  <button
                    onClick={() => handleSkip(idea.id)}
                    disabled={!!busy}
                    className="px-2 py-0.5 rounded text-xs text-gray-500 hover:text-red-400 hover:bg-red-400/10 transition-all disabled:opacity-40"
                  >
                    Skip
                  </button>
                  <button
                    onClick={() => handleApprove(idea.id)}
                    disabled={!!busy}
                    className="px-2 py-0.5 rounded text-xs font-medium transition-all disabled:opacity-40"
                    style={{ background: '#ff5c35', color: 'white' }}
                  >
                    {busy === 'approving' ? '…' : 'Generate'}
                  </button>
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
