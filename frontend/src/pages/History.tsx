import { useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Panel from '../components/Panel'
import { percent } from '../lib/format'
import { useIRISStore } from '../store/irisStore'

const tone = (v: number | null) => (v == null ? 'label' : v >= 0 ? 'up' : 'down')

export default function History() {
  const { historyItems: items, historyLoading: loading, historyError: error, loadHistory } = useIRISStore()
  const navigate = useNavigate()

  useEffect(() => { loadHistory() }, [loadHistory])

  if (error) return <div className="alert" role="alert">{error}</div>
  return (
    <Panel title="Run history" flush>
      {items.length === 0 ? (
        <p className={`panel-body ${loading ? 'loading' : 'label'}`}>{loading ? 'LOADING…' : 'No runs yet.'}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th className="left">Run</th><th className="left">Asset</th><th className="left">Period</th>
                <th>Sharpe</th><th>CAGR</th><th>Max drawdown</th><th>Run on</th>
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.run_id} className="cursor-pointer" onClick={() => navigate(`/history/${r.run_id}`)}>
                  <td className="left"><Link className="amber" to={`/history/${r.run_id}`} onClick={(e) => e.stopPropagation()}>{r.run_id}</Link></td>
                  <td className="left">{r.asset}</td>
                  <td className="left">{r.start_date} → {r.end_date}</td>
                  <td className={tone(r.sharpe)}>{r.sharpe?.toFixed(2) ?? '—'}</td>
                  <td className={tone(r.cagr)}>{r.cagr == null ? '—' : percent(r.cagr)}</td>
                  <td>{r.max_drawdown == null ? '—' : percent(r.max_drawdown)}</td>
                  <td className="label">{new Date(r.created_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  )
}
