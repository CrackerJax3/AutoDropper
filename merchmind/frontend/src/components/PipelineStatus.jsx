import { usePipeline } from '../hooks/usePipeline'

const STEPS = [
  { key: 'scan', label: 'Scan' },
  { key: 'score', label: 'Score' },
  { key: 'design', label: 'Design' },
  { key: 'printful', label: 'Printful' },
  { key: 'etsy', label: 'Etsy' },
]

export default function PipelineStatus() {
  const { status } = usePipeline()
  const completed = status?.steps_completed || []
  const current = status?.current_step
  const runStatus = status?.status

  return (
    <div className="card p-4">
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-syne font-semibold text-sm text-gray-300">Pipeline</h2>
        {runStatus && runStatus !== 'idle' && (
          <span className={`text-xs font-mono px-2 py-0.5 rounded-full
            ${runStatus === 'running' ? 'bg-accent-orange/20 text-accent-orange' :
              runStatus === 'completed' ? 'bg-accent-green/20 text-accent-green' :
              runStatus === 'failed' ? 'bg-red-500/20 text-red-400' :
              'bg-gray-700 text-gray-400'}`}>
            {runStatus.toUpperCase()}
          </span>
        )}
      </div>

      <div className="flex items-center gap-2">
        {STEPS.map((step, i) => {
          const isDone = completed.includes(step.key)
          const isActive = current === step.key
          const isPending = !isDone && !isActive

          return (
            <div key={step.key} className="flex items-center gap-2 flex-1">
              <div className="flex flex-col items-center gap-1">
                <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-mono
                  ${isDone ? 'bg-accent-green text-bg-primary' :
                    isActive ? 'bg-accent-orange text-white' :
                    'bg-bg-tertiary text-gray-600'}`}>
                  {isDone ? '✓' : isActive ? (
                    <span className="w-2 h-2 rounded-full bg-white pulse-dot" />
                  ) : (i + 1)}
                </div>
                <span className={`text-xs font-mono
                  ${isDone ? 'text-accent-green' :
                    isActive ? 'text-accent-orange' :
                    'text-gray-600'}`}>
                  {step.label}
                </span>
              </div>
              {i < STEPS.length - 1 && (
                <div className={`flex-1 h-px mt-[-14px]
                  ${isDone ? 'bg-accent-green' : 'bg-gray-700'}`} />
              )}
            </div>
          )
        })}
      </div>

      {status?.ideas_found > 0 && (
        <div className="flex gap-4 mt-3 pt-3 border-t text-xs font-mono"
             style={{ borderColor: 'rgba(255,255,255,0.07)' }}>
          <span className="text-gray-500">Ideas: <span className="text-white">{status.ideas_found}</span></span>
          <span className="text-gray-500">Designs: <span className="text-white">{status.designs_generated}</span></span>
          <span className="text-gray-500">Listings: <span className="text-white">{status.listings_posted}</span></span>
        </div>
      )}
    </div>
  )
}
