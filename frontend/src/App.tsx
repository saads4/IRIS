import { useEffect } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import AutomateModal from './components/AutomateModal'
import TopNavigation from './components/TopNavigation'
import Deployments from './pages/Deployments'
import History from './pages/History'
import HistoryDetail from './pages/HistoryDetail'
import Settings from './pages/Settings'
import StrategyLab from './pages/StrategyLab'
import { useIRISStore } from './store/irisStore'

export default function App() {
  const checkHealth = useIRISStore((s) => s.checkHealth)
  const automateTarget = useIRISStore((s) => s.automateTarget)

  useEffect(() => {
    checkHealth()
    const interval = setInterval(checkHealth, 15000)
    return () => clearInterval(interval)
  }, [checkHealth])

  return (
    <>
      <TopNavigation />
      <main className="workspace">
        <Routes>
          <Route path="/" element={<StrategyLab />} />
          <Route path="/history" element={<History />} />
          <Route path="/history/:runId" element={<HistoryDetail />} />
          <Route path="/paper-trading" element={<Deployments />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={
            <p>Page not found. <Link to="/" className="amber">Go to the Lab</Link></p>
          } />
        </Routes>
      </main>
      {automateTarget && <AutomateModal key={automateTarget.tearsheet.run_id} {...automateTarget} />}
    </>
  )
}
