import type { Tearsheet } from '../../api/client'
import { SERIES } from '../../lib/theme'
import Panel from '../Panel'
import TimeSeriesChart from './TimeSeriesChart'

/** Percent below the running peak */
function drawdown(equity: number[]) {
  let peak = 0
  return equity.map((v) => {
    peak = Math.max(peak, v)
    return peak ? (v / peak - 1) * 100 : 0
  })
}

export default function DrawdownChart({ tearsheet: { trader, expert } }: { tearsheet: Tearsheet }) {
  return (
    <Panel title="Drawdown">
      <TimeSeriesChart dates={trader.dates} height={170} domain={['auto', 0]}
        axisFormat={(v) => `${v.toFixed(0)}%`} valueFormat={(v) => `${v.toFixed(1)}%`}
        series={[
          { name: 'Trader', color: SERIES.trader, values: drawdown(trader.equity_curve), filled: true },
          { name: 'Expert', color: SERIES.expert, values: drawdown(expert.equity_curve), filled: true },
        ]} />
    </Panel>
  )
}
