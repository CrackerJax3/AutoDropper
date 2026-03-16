import { useState, useEffect } from 'react'
import api from '../api/client'
import PipelineStatus from './PipelineStatus'
import IdeaFeed from './IdeaFeed'
import DesignQueue from './DesignQueue'
import ListingsTable from './ListingsTable'
import SeoPreview from './SeoPreview'
import ActivityLog from './ActivityLog'

function StatCard({ label, value, sub, accent }) {
  return (
    <div className="card p-4">
      <p className="text-xs font-mono text-gray-500 mb-1">{label}</p>
      <p className="font-syne font-bold text-2xl" style={{ color: accent || 'white' }}>
        {value ?? '—'}
      </p>
      {sub && <p className="text-xs text-gray-600 mt-0.5">{sub}</p>}
    </div>
  )
}

export default function Dashboard() {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    const fetch = async () => {
      try {
        const { data } = await api.get('/dashboard/stats')
        setStats(data)
      } catch {}
    }
    fetch()
    const iv = setInterval(fetch, 30000)
    return () => clearInterval(iv)
  }, [])

  return (
    <div className="space-y-4 max-w-screen-xl mx-auto">
      {/* Stats row */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard
          label="IDEAS (7D)"
          value={stats?.ideas_7d}
          sub="trending topics scanned"
          accent="#ff5c35"
        />
        <StatCard
          label="DESIGNS"
          value={stats?.designs_total}
          sub="PNGs generated"
          accent="#ffb84d"
        />
        <StatCard
          label="LIVE LISTINGS"
          value={stats?.live_listings}
          sub="active on Etsy"
          accent="#5de0a0"
        />
        <StatCard
          label="REVENUE (30D)"
          value={stats?.revenue_30d !== undefined ? `$${stats.revenue_30d.toFixed(2)}` : null}
          sub="estimated earnings"
          accent="#60a5fa"
        />
      </div>

      {/* Pipeline status */}
      <PipelineStatus />

      {/* Two-column: Idea Feed + Design Queue */}
      <div className="grid grid-cols-2 gap-4" style={{ height: 380 }}>
        <IdeaFeed />
        <DesignQueue />
      </div>

      {/* Two-column: Listings + SEO Preview */}
      <div className="grid grid-cols-2 gap-4" style={{ height: 280 }}>
        <ListingsTable />
        <SeoPreview />
      </div>

      {/* Activity Log */}
      <ActivityLog />
    </div>
  )
}
