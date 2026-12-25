import type { Tearsheet } from '../../api/client'
import { SERIES } from '../../lib/theme'
import Panel from '../Panel'
import TimeSeriesChart from './TimeSeriesChart'

const WINDOW = 63 // about one quarter of trading days
const MIN_ACTIVE_DAYS = 10 // with fewer, the ratio is noise from a nearly flat curve
const DAILY_RISK_FREE = 0.04 / 252 // the rate the backend uses

/** Null until a full window is available, and while the strategy sits mostly in cash. */
function rollingSharpe(equity: number[]): (number | null)[] {
  const returns = equity.map((v, i) => (i && equity[i - 1] > 0 ? v / equity[i - 1] - 1 : 0))
  return equity.map((_, i) => {
    if (i < WINDOW) return null
    const slice = returns.slice(i - WINDOW + 1, i + 1)
    if (slice.filter((r) => r !== 0).length < MIN_ACTIVE_DAYS) return null
    const mean = slice.reduce((a, b) => a + b, 0) / WINDOW
    const std = Math.sqrt(slice.reduce((a, b) => a + (b - mean) ** 2, 0) / (WINDOW - 1))
    return std < 1e-9 ? null : ((mean - DAILY_RISK_FREE) / std) * Math.sqrt(252)
  })
}

export default function RollingSharpe({ tearsheet: { trader, expert } }: { tearsheet: Tearsheet }) {
  if (trader.equity_curve.length < WINDOW + 2) return null
  return (
    <Panel title={`Rolling Sharpe ${WINDOW}D`}>
      <TimeSeriesChart dates={trader.dates} height={170}
        axisFormat={(v) => v.toFixed(1)} valueFormat={(v) => v.toFixed(2)}
        series={[
          { name: 'Trader', color: SERIES.trader, values: rollingSharpe(trader.equity_curve) },
          { name: 'Expert', color: SERIES.expert, values: rollingSharpe(expert.equity_curve) },
        ]} />
    </Panel>
  )
}
