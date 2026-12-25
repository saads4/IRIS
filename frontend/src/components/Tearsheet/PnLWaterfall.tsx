import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Tearsheet } from '../../api/client'
import { AXIS_TICK, SERIES, TOOLTIP_STYLE } from '../../lib/theme'
import Panel from '../Panel'

export default function PnLWaterfall({ tearsheet }: { tearsheet: Tearsheet }) {
  const data = tearsheet.trader.trade_log
    .filter((t) => t.pnl_pct != null)
    .map((t, i) => ({ name: `T${i + 1}`, pnl: Number(t.pnl_pct), date: t.date, reason: t.reason }))
  if (data.length === 0) return null

  return (
    <Panel title="P&L per closed trade">
      <ResponsiveContainer width="100%" height={170}>
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="#1c1c1c" vertical={false} />
          <XAxis dataKey="name" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: '#444' }} />
          <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} orientation="right" tickFormatter={(v: number) => `${v.toFixed(1)}%`} />
          <ReferenceLine y={0} stroke="#444" />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: 'var(--raised)' }} itemStyle={{ color: 'var(--text)' }}
            formatter={(v) => [`${Number(v).toFixed(2)}%`, 'P&L']}
            labelFormatter={(label, items) => {
              const trade = items?.[0]?.payload as (typeof data)[number] | undefined
              return trade ? `${label} · ${trade.date}${trade.reason ? ` · ${trade.reason}` : ''}` : label
            }} />
          <Bar dataKey="pnl" radius={2} maxBarSize={24} isAnimationActive={false}>
            {data.map((d) => <Cell key={d.name} fill={d.pnl >= 0 ? SERIES.gain : SERIES.loss} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </Panel>
  )
}
