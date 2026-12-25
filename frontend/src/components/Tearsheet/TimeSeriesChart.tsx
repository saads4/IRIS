import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fullDate, monthYear } from '../../lib/format'
import { AXIS_TICK, TOOLTIP_STYLE } from '../../lib/theme'

export interface Series {
  name: string
  color: string
  values: (number | null)[]
  dashed?: boolean
  filled?: boolean
}

interface Props {
  dates: string[]
  series: Series[]
  height: number
  axisFormat: (v: number) => string
  valueFormat: (v: number) => string
  domain?: [number | 'auto', number | 'auto']
}

/** The date-based chart behind the equity, drawdown, Sharpe and Monte Carlo cards. */
export default function TimeSeriesChart({ dates, series, height, axisFormat, valueFormat, domain = ['auto', 'auto'] }: Props) {
  const data = dates.map((date, i) => ({ date, ...Object.fromEntries(series.map((s) => [s.name, s.values[i] ?? null])) }))
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={data} margin={{ top: 8, right: 0, left: 8, bottom: 0 }}>
        <CartesianGrid stroke="#1c1c1c" vertical={false} />
        <XAxis dataKey="date" tickFormatter={monthYear} tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: '#444' }} minTickGap={50} />
        <YAxis tickFormatter={axisFormat} tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} orientation="right" domain={domain} />
        <Tooltip contentStyle={TOOLTIP_STYLE} labelFormatter={(d) => fullDate(String(d))} cursor={{ stroke: '#ff9e1b', strokeDasharray: '2 2' }} itemStyle={{ color: 'var(--text)' }} formatter={(v, name) => [valueFormat(Number(v)), name]} />
        {series.map((s) => {
          const shared = {
            type: 'linear' as const, dataKey: s.name, stroke: s.color, strokeWidth: s.dashed ? 1.25 : 1.75,
            strokeDasharray: s.dashed ? '4 4' : undefined, dot: false as const, isAnimationActive: false,
          }
          return s.filled ? <Area key={s.name} {...shared} fill={s.color} fillOpacity={0.15} /> : <Line key={s.name} {...shared} />
        })}
      </ComposedChart>
    </ResponsiveContainer>
  )
}
