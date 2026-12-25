import type { Tearsheet } from '../../api/client'
import { percent, titleCase } from '../../lib/format'
import Panel from '../Panel'

const LABELS: Record<string, string> = {
  target_vol: 'Target volatility',
  avg_exposure: 'Average exposure',
  garch_vol_now: 'GARCH volatility now',
  egarch_vol_now: 'EGARCH volatility now',
  mu_annual: 'Drift used (annual)',
  var_95_pct: 'VaR 95% (of capital)',
  cvar_95_pct: 'CVaR 95% (of capital)',
  return_dist_p5: 'Return, 5th percentile',
  return_dist_p50: 'Return, median',
  return_dist_p95: 'Return, 95th percentile',
  last_vol_used: 'Volatility used',
  am_put_binomial: 'American put (binomial)',
  cointegration_pvalue: 'Cointegration p-value',
  ols_hedge_ratio: 'OLS hedge ratio',
  bull_regime_pct: 'Time in bull regime',
  bull_mean_return_ann: 'Bull return (annual)',
  bear_mean_return_ann: 'Bear return (annual)',
  bull_volatility_ann: 'Bull volatility (annual)',
  bear_volatility_ann: 'Bear volatility (annual)',
  avg_entry_vs_vwap_bps: 'Entry vs VWAP (bps)',
  simulated_share_of_curve: 'Simulated share of curve',
  bond_etf: 'Bond ETF',
  dv01: 'DV01',
}
const PERCENT = /vol|exposure|mu_annual|_pct$|return_|time_in_market|simulated_share|yield_curve|final_rate|theta|_w_/

function label(key: string) {
  const weight = key.match(/^(mvo|bl)_w_(.+)$/)
  if (weight) return `${weight[1] === 'mvo' ? 'Mean-variance' : 'Black-Litterman'} weight ${weight[2]}`
  return LABELS[key] ?? titleCase(key)
}

function format(key: string, v: number | string | boolean | null) {
  if (v === null) return '—'
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  if (typeof v === 'string') return v
  if (PERCENT.test(key)) return percent(v)
  return v.toLocaleString('en-US', { maximumFractionDigits: 4 })
}

export default function ExpertAnalytics({ tearsheet: { expert, expert_type } }: { tearsheet: Tearsheet }) {
  const entries = Object.entries(expert.metrics)
  if (entries.length === 0) return null
  const simulated = expert.metrics.simulated_share_of_curve
  return (
    <Panel title={`${titleCase(expert_type)} model`}>
      {typeof simulated === 'number' && (
        <p className="amber mb-2">
          {percent(simulated, 0)} of this expert's curve comes from a simulated interest-rate path, not from market prices.
        </p>
      )}
      <dl className="facts">
        {entries.map(([key, value]) => (
          <div key={key}>
            <dt>{label(key)}</dt>
            <dd>{format(key, value)}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  )
}
