import type { ReactNode } from 'react'
import type { Tearsheet } from '../../api/client'
import { money, titleCase } from '../../lib/format'
import { useIRISStore } from '../../store/irisStore'
import Panel from '../Panel'
import ComparisonTable from './ComparisonTable'
import DrawdownChart from './DrawdownChart'
import EquityCurve from './EquityCurve'
import ExpertAnalytics from './ExpertAnalytics'
import MonteCarloFan from './MonteCarloFan'
import PnLWaterfall from './PnLWaterfall'
import RollingSharpe from './RollingSharpe'
import TradeBlotter from './TradeBlotter'

export default function TearsheetLayout({ tearsheet }: { tearsheet: Tearsheet }) {
  const openAutomateModal = useIRISStore((s) => s.openAutomateModal)
  const { strategy_spec: spec, expert_automation_blocker: blocker } = tearsheet
  const bps = (fraction: number) => Number((fraction * 10_000).toFixed(2))

  return (
    <>
      <div className="panel quote-line">
        <span className="symbol">{spec.asset}</span>
        <span>{spec.start_date} → {spec.end_date}</span>
        <Fact label="Capital">{money(spec.initial_capital, tearsheet.currency)}</Fact>
        <Fact label="Costs">{bps(spec.commission_pct)}+{bps(spec.slippage_pct)} bps</Fact>
        <Fact label="Expert">{titleCase(tearsheet.expert_type)}</Fact>
        <Fact label="Run">{tearsheet.run_id}</Fact>
        <div className="actions">
          <button className="btn btn-primary" onClick={() => openAutomateModal(tearsheet, false)}>Automate strategy</button>
          <button className="btn" onClick={() => openAutomateModal(tearsheet, true)} disabled={!!blocker}>Automate expert</button>
        </div>
        {blocker && <p className="label w-full">Expert cannot be automated: {blocker}</p>}
      </div>

      {spec.warnings?.map((w) => <div key={w} className="notice" role="status">{w}</div>)}

      <div className="pair lead">
        <EquityCurve tearsheet={tearsheet} />
        <ComparisonTable tearsheet={tearsheet} />
      </div>
      <div className="pair">
        <Panel title="Analysis"><p className="pre">{tearsheet.narrative}</p></Panel>
        <Panel title="Rules executed"><pre className="pre">{spec.parsed_rules_text || 'Not recorded'}</pre></Panel>
      </div>
      <div className="pair">
        <DrawdownChart tearsheet={tearsheet} />
        <RollingSharpe tearsheet={tearsheet} />
      </div>
      <div className="pair">
        <PnLWaterfall tearsheet={tearsheet} />
        <MonteCarloFan tearsheet={tearsheet} />
      </div>
      <div className="pair">
        <TradeBlotter title="Trades" trades={tearsheet.trader.trade_log} currency={tearsheet.currency} />
        <ExpertAnalytics tearsheet={tearsheet} />
      </div>
    </>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return <span><span className="label">{label}</span> {children}</span>
}
