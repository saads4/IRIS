import { useState } from 'react'
import type { Tearsheet } from '../../api/client'
import { compactMoney, money } from '../../lib/format'
import { SERIES } from '../../lib/theme'
import Panel from '../Panel'
import TimeSeriesChart from './TimeSeriesChart'
import type { Series } from './TimeSeriesChart'

export default function EquityCurve({ tearsheet }: { tearsheet: Tearsheet }) {
  const [hidden, setHidden] = useState<string[]>([])
  const { trader, expert, benchmark_equity: benchmark, currency } = tearsheet

  const series: Series[] = [
    ...(benchmark.length ? [{ name: tearsheet.benchmark_name ?? 'SPY', color: SERIES.benchmark, values: benchmark, dashed: true }] : []),
    { name: 'Expert', color: SERIES.expert, values: expert.equity_curve },
    { name: 'Trader', color: SERIES.trader, values: trader.equity_curve },
  ]
  const toggle = (name: string) =>
    setHidden(hidden.includes(name) ? hidden.filter((n) => n !== name) : [...hidden, name])

  return (
    <Panel title="Equity" extra={
      <span className="flex gap-1">
        {series.toReversed().map(({ name, color }) => (
          <button key={name} className="btn btn-sm series-toggle" aria-pressed={!hidden.includes(name)} onClick={() => toggle(name)}>
            <span className="swatch" style={{ background: color }} />{name}
          </button>
        ))}
      </span>
    }>
      <TimeSeriesChart dates={trader.dates} series={series.filter((s) => !hidden.includes(s.name))} height={250}
        axisFormat={(v) => compactMoney(v, currency)} valueFormat={(v) => money(v, currency)} />
    </Panel>
  )
}
