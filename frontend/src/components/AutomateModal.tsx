import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { automateStrategy, errorMessage, getAutomationModes } from '../api/client'
import type { DeploymentMode, Tearsheet } from '../api/client'
import { titleCase } from '../lib/format'
import { useIRISStore } from '../store/irisStore'
import Panel from './Panel'

export default function AutomateModal({ tearsheet, useExpert }: { tearsheet: Tearsheet; useExpert: boolean }) {
  const close = useIRISStore((s) => s.closeAutomateModal)
  const navigate = useNavigate()
  const [mode, setMode] = useState<DeploymentMode>('simulation')
  const [alpacaReady, setAlpacaReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getAutomationModes().then((m) => setAlpacaReady(m.alpaca_paper)).catch((err) => setError(errorMessage(err)))
  }, [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !busy) close() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [busy, close])

  const alpacaBlocker =
    useExpert ? 'Experts size positions continuously, so they can only be simulated.'
    : tearsheet.currency === 'INR' ? 'Alpaca only trades US-listed assets.'
    : !alpacaReady ? 'Set ALPACA_API_KEY and ALPACA_SECRET_KEY in .env to enable this.'
    : null

  const deploy = async () => {
    setBusy(true)
    setError(null)
    try {
      await automateStrategy(tearsheet.run_id, mode, useExpert)
      close()
      navigate('/paper-trading') // the new deployment is at the top of the list
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  const strategy = useExpert ? `the ${titleCase(tearsheet.expert_type)} expert` : 'your strategy'
  return (
    <div className="overlay" onClick={(e) => { if (e.target === e.currentTarget && !busy) close() }}>
      <div role="dialog" aria-modal="true" aria-label="Automate" className="w-full max-w-lg">
        <Panel title={`Automate ${strategy} on ${tearsheet.strategy_spec.asset}`}>
          <div className="form" style={{ gap: 8 }}>
            <Option title="Local simulation" description="Simulated cash, updated after each daily close."
              checked={mode === 'simulation'} onSelect={() => setMode('simulation')} />
            <Option title="Alpaca paper account" disabled={alpacaBlocker !== null}
              description={alpacaBlocker ?? 'Orders on your Alpaca paper account, filled at the next open.'}
              checked={mode === 'alpaca_paper'} onSelect={() => setMode('alpaca_paper')} />
            {error && <div className="alert" role="alert">{error}</div>}
            <div className="flex justify-end gap-2">
              <button className="btn" onClick={close} disabled={busy}>Cancel</button>
              <button className="btn btn-primary" onClick={deploy} disabled={busy} autoFocus>{busy ? 'DEPLOYING…' : 'DEPLOY'}</button>
            </div>
          </div>
        </Panel>
      </div>
    </div>
  )
}

function Option({ title, description, checked, onSelect, disabled = false }: {
  title: string; description: string; checked: boolean; onSelect: () => void; disabled?: boolean
}) {
  return (
    <label className="option">
      <input type="radio" name="automation-mode" checked={checked} onChange={onSelect} disabled={disabled} />
      <span>{title}<span className="label block">{description}</span></span>
    </label>
  )
}
