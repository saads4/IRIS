import type { Tearsheet, TearsheetMetrics } from '../../api/client'
import { percent } from '../../lib/format'
import { SERIES } from '../../lib/theme'
import Panel from '../Panel'

const pct = (v: number) => percent(v)
const ratio = (v: number) => v.toFixed(2)

const ROWS: { label: string; key: keyof TearsheetMetrics; format: (v: number) => string; best: 'high' | 'low' | null }[] = [
  { label: 'Total return', key: 'total_return', format: pct, best: 'high' },
  { label: 'CAGR', key: 'cagr', format: pct, best: 'high' },
  { label: 'Sharpe', key: 'sharpe', format: ratio, best: 'high' },
  { label: 'Sortino', key: 'sortino', format: ratio, best: 'high' },
  { label: 'Calmar', key: 'calmar', format: ratio, best: 'high' },
  // Drawdowns are negative, so the highest is the mildest.
  { label: 'Max drawdown', key: 'max_drawdown', format: pct, best: 'high' },
  { label: 'Volatility', key: 'volatility', format: pct, best: 'low' },
  { label: 'Win rate', key: 'win_rate', format: pct, best: 'high' },
  { label: 'Closed trades', key: 'trade_count', format: String, best: null },
]

export default function ComparisonTable({ tearsheet }: { tearsheet: Tearsheet }) {
  const columns = [
    { label: 'Trader', metrics: tearsheet.trader_metrics, color: SERIES.trader },
    { label: 'Expert', metrics: tearsheet.expert_metrics, color: SERIES.expert },
    ...(tearsheet.benchmark_equity.length
      ? [{ label: tearsheet.benchmark_name ?? 'SPY', metrics: tearsheet.benchmark_metrics, color: SERIES.benchmark }] : []),
  ]
  return (
    <Panel title="Performance" flush>
      <div className="overflow-x-auto">
        <table className="table">
          <thead>
            <tr>
              <th className="left">Best in row is bold</th>
              {columns.map((c) => (
                <th key={c.label}><span className="swatch align-middle" style={{ background: c.color }} /> {c.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map(({ label, key, format, best }) => {
              // Trade figures mean nothing for a series that closed no trades.
              const values = columns.map(({ metrics }) =>
                (key === 'win_rate' || key === 'trade_count') && !metrics.trade_count ? null : metrics[key])
              const known = values.filter((v) => v !== null)
              const top = best && new Set(known).size > 1 ? Math[best === 'high' ? 'max' : 'min'](...known) : null
              return (
                <tr key={key}>
                  <td className="left label">{label}</td>
                  {values.map((v, i) => (
                    <td key={columns[i].label} className={v !== null && v === top ? 'best' : ''}>{v === null ? '—' : format(v)}</td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}
