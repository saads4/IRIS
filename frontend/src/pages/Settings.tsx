import { useState } from 'react'
import { AssetField, CapitalField, ExpertField, NumberField } from '../components/BacktestFields'
import Panel from '../components/Panel'
import { useIRISStore } from '../store/irisStore'

export default function Settings() {
  const saveDefaults = useIRISStore((s) => s.saveDefaults)
  const [saved, setSaved] = useState(false)

  const handleSave = () => {
    saveDefaults()
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  return (
    <div className="max-w-md">
      <Panel title="Backtest defaults">
        <div className="form">
          <AssetField label="Asset" />
          <CapitalField />
          <NumberField label="Commission bps" name="commissionBps" min={0} max={100} />
          <NumberField label="Slippage bps" name="slippageBps" min={0} max={100} />
          <NumberField label="Max position %" name="maxPositionPct" min={1} max={100} />
          <NumberField label="MC paths" name="mcPaths" min={100} max={50000} step={100} />
          <ExpertField label="Expert" />
          <button className="btn btn-primary" onClick={handleSave}>{saved ? 'SAVED' : 'SAVE IN THIS BROWSER'}</button>
        </div>
      </Panel>
    </div>
  )
}
