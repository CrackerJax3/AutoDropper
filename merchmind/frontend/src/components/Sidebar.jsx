export default function Sidebar() {
  const items = [
    { icon: '⬡', label: 'Dashboard', active: true },
    { icon: '💡', label: 'Ideas' },
    { icon: '🎨', label: 'Designs' },
    { icon: '🏪', label: 'Listings' },
    { icon: '⚙️', label: 'Settings' },
  ]

  return (
    <aside className="w-16 flex flex-col items-center py-6 gap-6 border-r"
           style={{ borderColor: 'rgba(255,255,255,0.07)', background: '#111114' }}>
      {/* Logo mark */}
      <div className="w-8 h-8 rounded-lg flex items-center justify-center"
           style={{ background: '#ff5c35' }}>
        <span className="font-syne font-bold text-sm text-white">M</span>
      </div>
      <nav className="flex flex-col gap-2 mt-4">
        {items.map((item) => (
          <button
            key={item.label}
            title={item.label}
            className={`w-10 h-10 rounded-lg flex items-center justify-center text-lg transition-all
              ${item.active
                ? 'bg-accent-orange text-white'
                : 'text-gray-500 hover:bg-bg-tertiary hover:text-gray-300'
              }`}
          >
            {item.icon}
          </button>
        ))}
      </nav>
    </aside>
  )
}
