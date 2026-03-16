import { useState, useEffect } from 'react'
import api from '../api/client'

const STATUS_DOT = {
  ready: { color: '#5de0a0', label: 'Ready' },
  generating: { color: '#ffb84d', label: 'Generating' },
  uploaded: { color: '#60a5fa', label: 'Uploaded' },
  failed: { color: '#ef4444', label: 'Failed' },
}

function DesignModal({ design, onClose }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4"
         style={{ background: 'rgba(0,0,0,0.8)' }}
         onClick={onClose}>
      <div className="card max-w-lg w-full p-4" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-syne font-semibold text-sm">Design #{design.id}</h3>
          <button onClick={onClose} className="text-gray-500 hover:text-white text-lg">✕</button>
        </div>
        {design.image_path ? (
          <img
            src={`/designs/${design.image_path.split('/').pop()}`}
            alt="Design"
            className="w-full rounded-lg mb-3"
            style={{ background: '#333', maxHeight: 400, objectFit: 'contain' }}
          />
        ) : design.mockup_url ? (
          <img src={design.mockup_url} alt="Mockup" className="w-full rounded-lg mb-3" />
        ) : (
          <div className="w-full h-48 rounded-lg bg-bg-tertiary flex items-center justify-center text-gray-600 mb-3">
            No image
          </div>
        )}
        {design.prompt_used && (
          <div className="rounded-lg p-3" style={{ background: '#18181c' }}>
            <p className="text-xs text-gray-500 mb-1 font-mono">PROMPT</p>
            <p className="text-xs text-gray-300 leading-relaxed">{design.prompt_used}</p>
          </div>
        )}
        <div className="flex gap-2 mt-3 text-xs font-mono text-gray-500">
          <span>Status: <span className="text-white">{design.status}</span></span>
          {design.printful_product_id && (
            <span>Printful: <span className="text-white">{design.printful_product_id}</span></span>
          )}
        </div>
      </div>
    </div>
  )
}

export default function DesignQueue() {
  const [designs, setDesigns] = useState([])
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    const fetch = async () => {
      try {
        const { data } = await api.get('/designs', { params: { limit: 12 } })
        setDesigns(data.items || [])
      } catch {}
    }
    fetch()
    const iv = setInterval(fetch, 15000)
    return () => clearInterval(iv)
  }, [])

  const slots = [...designs, ...Array(Math.max(0, 9 - designs.length)).fill(null)]

  return (
    <div className="card flex flex-col h-full">
      <div className="flex items-center justify-between p-4 border-b"
           style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
        <h2 className="font-syne font-semibold text-sm">Design Queue</h2>
        <span className="text-xs font-mono text-gray-500">{designs.length} designs</span>
      </div>

      <div className="grid grid-cols-3 gap-2 p-3 overflow-y-auto">
        {slots.map((d, i) =>
          d ? (
            <button
              key={d.id}
              onClick={() => setSelected(d)}
              className="relative aspect-square rounded-lg overflow-hidden border transition-all hover:border-accent-orange/50"
              style={{ borderColor: 'rgba(255,255,255,0.1)', background: '#18181c' }}
            >
              {d.image_path ? (
                <img
                  src={`/designs/${d.image_path.split('/').pop()}`}
                  alt="design"
                  className="w-full h-full object-contain p-1"
                  style={{ background: '#222' }}
                />
              ) : d.mockup_url ? (
                <img src={d.mockup_url} alt="mockup" className="w-full h-full object-cover" />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-gray-600 text-xs font-mono">
                  {d.status === 'generating' ? (
                    <span className="w-4 h-4 border-2 border-accent-yellow border-t-transparent rounded-full animate-spin" />
                  ) : '—'}
                </div>
              )}
              {/* Status dot */}
              <span
                className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full"
                style={{ background: STATUS_DOT[d.status]?.color || '#666' }}
              />
            </button>
          ) : (
            <div
              key={`empty-${i}`}
              className="aspect-square rounded-lg border-2 border-dashed flex items-center justify-center text-gray-700 text-xs font-mono"
              style={{ borderColor: 'rgba(255,255,255,0.06)' }}
            >
              +
            </div>
          )
        )}
      </div>

      {selected && <DesignModal design={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}
