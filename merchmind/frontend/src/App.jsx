import { useState } from 'react'
import Sidebar from './components/Sidebar'
import Topbar from './components/Topbar'
import Dashboard from './components/Dashboard'

export default function App() {
  const [mode, setMode] = useState('manual')

  return (
    <div className="flex h-screen bg-bg-primary text-white font-inter overflow-hidden">
      <Sidebar />
      <div className="flex flex-col flex-1 min-w-0">
        <Topbar mode={mode} onModeChange={setMode} />
        <main className="flex-1 overflow-y-auto p-6">
          <Dashboard mode={mode} />
        </main>
      </div>
    </div>
  )
}
