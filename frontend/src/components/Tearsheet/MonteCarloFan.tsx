import type { Tearsheet } from '../../api/client'
import { compactMoney, money } from '../../lib/format'
import { SERIES } from '../../lib/theme'
import Panel from '../Panel'
import TimeSeriesChart from './TimeSeriesChart'

/** 5th, 50th and 95th percentile of the Risk Analysis expert's simulated paths */
export default function MonteCarloFan({ tearsheet: { trader, expert, currency } }: { tearsheet: Tearsheet }) {
  // Runs saved by older versions hold raw sample paths here instead of the three bands.
  if (expert.paths?.length !== 3) return null
  const [p5, p50, p95] = expert.paths
  return (
    <Panel title="Expert Monte Carlo range">
      <TimeSeriesChart dates={trader.dates} height={170}
        axisFormat={(v) => compactMoney(v, currency)} valueFormat={(v) => money(v, currency)}
        series={[
          { name: '95th percentile', color: SERIES.benchmark, values: p95, dashed: true },
          { name: 'Median', color: SERIES.expert, values: p50 },
          { name: '5th percentile', color: SERIES.benchmark, values: p5, dashed: true },
        ]} />
    </Panel>
  )
}
