import { useState, useEffect } from 'react'
import api from '../api/client'

export default function SeoPreview() {
  const [listing, setListing] = useState(null)

  useEffect(() => {
    const fetch = async () => {
      try {
        const { data } = await api.get('/listings', { params: { status: 'live', limit: 1 } })
        if (data.items?.length > 0) setListing(data.items[0])
      } catch {}
    }
    fetch()
    const iv = setInterval(fetch, 30000)
    return () => clearInterval(iv)
  }, [])

  return (
    <div className="card flex flex-col h-full">
      <div className="p-4 border-b" style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
        <h2 className="font-syne font-semibold text-sm">SEO Preview</h2>
      </div>
      <div className="flex-1 overflow-y-auto p-4">
        {!listing ? (
          <div className="text-center text-sm text-gray-500 mt-8">
            No live listings yet. Run the pipeline to generate SEO copy.
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <p className="text-xs font-mono text-gray-500 mb-1">TITLE</p>
              <p className="text-sm text-gray-200 leading-snug">{listing.title}</p>
            </div>
            <div>
              <p className="text-xs font-mono text-gray-500 mb-1">DESCRIPTION</p>
              <p className="text-xs text-gray-400 leading-relaxed line-clamp-6">{listing.description}</p>
            </div>
            <div>
              <p className="text-xs font-mono text-gray-500 mb-2">TAGS</p>
              <div className="flex flex-wrap gap-1.5">
                {(listing.tags || []).map((tag, i) => (
                  <span key={i}
                        className="px-2 py-0.5 rounded-md text-xs font-mono text-gray-300"
                        style={{ background: '#18181c', border: '1px solid rgba(255,255,255,0.1)' }}>
                    {tag}
                  </span>
                ))}
              </div>
            </div>
            {listing.price && (
              <div>
                <p className="text-xs font-mono text-gray-500 mb-1">PRICE</p>
                <p className="text-lg font-syne font-bold" style={{ color: '#5de0a0' }}>
                  ${listing.price.toFixed(2)}
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
