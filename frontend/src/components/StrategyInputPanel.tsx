import { useState } from 'react'
import { errorMessage } from '../api/client'
import { useIRISStore } from '../store/irisStore'
import { AssetField, CapitalField, ExpertField, NumberField } from './BacktestFields'
import ConfigField from './ConfigField'
import Panel from './Panel'

const PLACEHOLDER = 'Describe your strategy in plain English, e.g. Buy when the 50-day MA crosses above the 200-day MA, sell when RSI exceeds 70'

export default function StrategyInputPanel() {
  const { prompt, startDate, endDate, appPhase, setInput, autofill, runPipeline } = useIRISStore()
  const [parsing, setParsing] = useState(false)
  const [parseError, setParseError] = useState<string | null>(null)
  const isRunning = appPhase === 'running'
  const cannotSubmit = isRunning || parsing || !prompt.trim()

  const handleAutofill = async () => {
    setParsing(true)
    setParseError(null)
    try {
      await autofill()
    } catch (err) {
      setParseError(errorMessage(err))
    } finally {
      setParsing(false)
    }
  }

  return (
    <Panel title="Strategy">
      <div className="form">
        <textarea className="input" aria-label="Strategy description" placeholder={PLACEHOLDER} rows={6}
          value={prompt} onChange={(e) => setInput('prompt', e.target.value)} disabled={isRunning} />
        <button className="btn" onClick={handleAutofill} disabled={cannotSubmit}
          title="Read the asset, dates, costs and expert from your description">
          {parsing ? 'Reading…' : 'Auto-fill form'}
        </button>
        {parseError && <div className="alert" role="alert">{parseError}</div>}

        <AssetField label="Asset" disabled={isRunning} />
        <ConfigField label="From">
          <input className="input" type="date" value={startDate} max={endDate} disabled={isRunning}
            onChange={(e) => setInput('startDate', e.target.value)} />
        </ConfigField>
        <ConfigField label="To">
          <input className="input" type="date" value={endDate} min={startDate} disabled={isRunning}
            onChange={(e) => setInput('endDate', e.target.value)} />
        </ConfigField>
        <CapitalField disabled={isRunning} />
        <NumberField label="Commission bps" name="commissionBps" min={0} max={100} disabled={isRunning} />
        <NumberField label="Slippage bps" name="slippageBps" min={0} max={100} disabled={isRunning} />
        <NumberField label="Max position %" name="maxPositionPct" min={1} max={100} disabled={isRunning} />
        <ExpertField label="Expert" disabled={isRunning} />
        <button className="btn btn-primary" onClick={runPipeline} disabled={cannotSubmit}>
          {isRunning ? 'RUNNING…' : 'RUN'}
        </button>
      </div>
    </Panel>
  )
}
