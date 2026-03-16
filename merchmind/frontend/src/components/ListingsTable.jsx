import { useState, useEffect } from 'react'
import api from '../api/client'

const STATUS_STYLE = {
  live: 'bg-accent-green/20 text-accent-green',
  draft: 'bg-gray-700/50 text-gray-400',
  pending: 'bg-accent-yellow/20 text-accent-yellow',
  failed: 'bg-red-500/20 text-red-400',
}

export default function ListingsTable() {
  const [listings, setListings] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetch = async () => {
      try {
        const { data } = await api.get('/listings', { params: { limit: 20 } })
        setListings(data.items || [])
      } catch {}
      setLoading(false)
    }
    fetch()
    const iv = setInterval(fetch, 30000)
    return () => clearInterval(iv)
  }, [])

  return (
    <div className="card flex flex-col h-full">
      <div className="flex items-center justify-between p-4 border-b"
           style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
        <h2 className="font-syne font-semibold text-sm">Listings</h2>
        <span className="text-xs font-mono text-gray-500">{listings.length} total</span>
      </div>

      <div className="flex-1 overflow-y-auto">
        {loading && <div className="p-6 text-center text-sm text-gray-500">Loading…</div>}
        {!loading && listings.length === 0 && (
          <div className="p-6 text-center text-sm text-gray-500">No listings yet.</div>
        )}
        <table className="w-full text-xs">
          <thead>
            <tr className="text-gray-500 font-mono border-b" style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
              <th className="text-left p-3 font-normal">Title</th>
              <th className="text-left p-3 font-normal">Type</th>
              <th className="text-right p-3 font-normal">Price</th>
              <th className="text-center p-3 font-normal">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: 'rgba(255,255,255,0.05)' }}>
            {listings.map((l) => (
              <tr key={l.id} className="hover:bg-bg-tertiary/30 transition-all">
                <td className="p-3">
                  {l.etsy_url ? (
                    <a href={l.etsy_url} target="_blank" rel="noreferrer"
                       className="text-gray-200 hover:text-accent-orange transition-colors line-clamp-1">
                      {l.title || '—'}
                    </a>
                  ) : (
                    <span className="text-gray-400 line-clamp-1">{l.title || '—'}</span>
                  )}
                </td>
                <td className="p-3 text-gray-500 capitalize">{l.product_type || '—'}</td>
                <td className="p-3 text-right font-mono text-gray-300">
                  {l.price ? `$${l.price.toFixed(2)}` : '—'}
                </td>
                <td className="p-3 text-center">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-mono ${STATUS_STYLE[l.status] || 'text-gray-500'}`}>
                    {l.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
