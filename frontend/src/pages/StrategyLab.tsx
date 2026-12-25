import AgentPipeline from '../components/AgentPipeline'
import ChatBot from '../components/ChatBot'
import StrategyInputPanel from '../components/StrategyInputPanel'
import TearsheetLayout from '../components/Tearsheet'
import { useIRISStore } from '../store/irisStore'

export default function StrategyLab() {
  const appPhase = useIRISStore((s) => s.appPhase)
  const error = useIRISStore((s) => s.error)
  const tearsheet = useIRISStore((s) => s.tearsheet)

  return (
    <div className="lab">
      <StrategyInputPanel />
      <div className="stack">
        {appPhase === 'idle'
          ? <p className="panel panel-body label">Enter a strategy and press RUN. Results appear here.</p>
          : <AgentPipeline />}
        {appPhase === 'error' && <div className="alert" role="alert">{error}</div>}
        {appPhase === 'complete' && tearsheet && <TearsheetLayout key={tearsheet.run_id} tearsheet={tearsheet} />}
      </div>
      <ChatBot />
    </div>
  )
}
