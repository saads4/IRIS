import { useCallback, useEffect, useState } from 'react'
import { errorMessage, getDeployment, listDeployments, stopDeployment, syncDeployment } from '../api/client'
import type { Deployment, DeploymentSummary } from '../api/client'
import Panel from '../components/Panel'
import TimeSeriesChart from '../components/Tearsheet/TimeSeriesChart'
import TradeBlotter from '../components/Tearsheet/TradeBlotter'
import { compactMoney, money, percent, titleCase } from '../lib/format'
import { SERIES } from '../lib/theme'

const tone = (v: number) => (v > 0 ? 'up' : v < 0 ? 'down' : '')
const strategyName = (d: DeploymentSummary) => (d.strategy === 'expert' ? `${titleCase(d.expert_type)} expert` : 'Trader')

export default function Deployments() {
  const [items, setItems] = useState<DeploymentSummary[] | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(
    () => listDeployments().then(
      (list) => { setItems(list); setError(null) },
      (err) => setError(errorMessage(err)),
    ), [])

  useEffect(() => { load() }, [load])

  const current = items?.find((d) => d.id === selected) ?? items?.[0]
  return (
    <div className="stack">
      {error && <div className="alert" role="alert">{error}</div>}
      <Panel title="Paper trading" flush>
        {!items?.length ? (
          <p className={`panel-body ${items ? 'label' : 'loading'}`}>
            {items ? 'Nothing deployed yet. Run a strategy, then press Automate strategy.' : error ? '' : 'LOADING…'}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th className="left">Asset</th><th className="left">Strategy</th><th className="left">Account</th><th className="left">Status</th>
                  <th>Position</th><th>Last price</th><th>Equity</th><th>Return</th><th>Prices as of</th>
                </tr>
              </thead>
              <tbody>
                {items.map((d) => (
                  <tr key={d.id} className="cursor-pointer" onClick={() => setSelected(d.id)}
                    style={d.id === current?.id ? { background: 'var(--raised)' } : undefined}>
                    <td className="left"><button className="amber cursor-pointer" aria-pressed={d.id === current?.id}>{d.asset}</button></td>
                    <td className="left">{strategyName(d)}</td>
                    <td className="left">{d.mode === 'alpaca_paper' ? 'Alpaca paper' : 'Simulation'}</td>
                    <td className={`left ${d.last_error ? 'down' : d.status === 'active' ? 'up' : 'label'}`}>{d.last_error ? 'error' : d.status}</td>
                    <td>{d.position_qty == null ? '—' : d.position_qty || 'Cash'}</td>
                    <td>{d.last_price == null ? '—' : money(d.last_price, d.currency, 2)}</td>
                    <td>{money(d.equity, d.currency)}</td>
                    <td className={tone(d.return_pct)}>{percent(d.return_pct, 2)}</td>
                    <td className="label">{d.as_of ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {current && <DeploymentDetail key={current.id} summary={current} onChange={load} />}
    </div>
  )
}

function DeploymentDetail({ summary: d, onChange }: { summary: DeploymentSummary; onChange: () => Promise<void> }) {
  const [detail, setDetail] = useState<Deployment | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [confirmingStop, setConfirmingStop] = useState(false)

  useEffect(() => {
    let live = true
    getDeployment(d.id).then((r) => live && setDetail(r)).catch((err) => live && setError(errorMessage(err)))
    return () => { live = false }
  }, [d.id])

  const perform = async (action: (id: string) => Promise<Deployment>) => {
    setBusy(true)
    setError(null)
    try {
      setDetail(await action(d.id))
      await onChange()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
      setConfirmingStop(false)
    }
  }

  const isBroker = d.mode === 'alpaca_paper'
  return (
    <>
      <div className="panel quote-line">
        <span className="symbol">{d.asset}</span>
        <span><span className="label">Deployed</span> {new Date(d.created_at).toLocaleString()}</span>
        {d.last_synced_at && <span><span className="label">Synced</span> {new Date(d.last_synced_at).toLocaleString()}</span>}
        {d.status === 'active' && (
          <div className="actions">
            {confirmingStop ? (
              <>
                {isBroker && <span className="label self-center">Unfilled orders are cancelled. Open positions stay at Alpaca.</span>}
                <button className="btn btn-danger" disabled={busy} onClick={() => perform(stopDeployment)}>Confirm stop</button>
                <button className="btn" onClick={() => setConfirmingStop(false)}>Keep running</button>
              </>
            ) : (
              <>
                <button className="btn" disabled={busy} onClick={() => perform(syncDeployment)}>{busy ? 'Syncing…' : 'Sync now'}</button>
                <button className="btn" disabled={busy} onClick={() => setConfirmingStop(true)}>Stop</button>
              </>
            )}
          </div>
        )}
      </div>
      {(error || d.last_error) && <div className="alert" role="alert">{error || d.last_error}</div>}
      <div className="pair">
        <Panel title="Rules executed"><pre className="pre">{d.rules}</pre></Panel>
        {detail && <TradeBlotter title={isBroker ? 'Orders' : 'Trades'} trades={detail.trades} currency={d.currency} showStatus={isBroker} />}
      </div>
      <Panel title="Equity since deployment">
        {detail && detail.dates.length > 1 ? (
          <TimeSeriesChart dates={detail.dates} height={220}
            series={[{ name: 'Equity', color: d.strategy === 'expert' ? SERIES.expert : SERIES.trader, values: detail.equity_curve }]}
            axisFormat={(v) => compactMoney(v, d.currency)} valueFormat={(v) => money(v, d.currency)} />
        ) : <p className="label">Starts with the first daily close after deployment.</p>}
      </Panel>
    </>
  )
}
