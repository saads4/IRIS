import type { TradeLogEntry } from '../../api/client'
import { money } from '../../lib/format'
import Panel from '../Panel'

/** Every fill, newest first */
export default function TradeBlotter({ title, trades, currency, showStatus = false }: {
  title: string; trades: TradeLogEntry[]; currency?: string; showStatus?: boolean
}) {
  return (
    <Panel title={title} flush>
      {trades.length === 0 ? <p className="panel-body label">No trades</p> : (
        <div className="scroll">
          <table className="table">
            <thead>
              <tr>
                <th className="left">Date</th><th className="left">Side</th><th>Quantity</th><th>Price</th><th>P&amp;L</th>
                <th className="left">{showStatus ? 'Status' : 'Reason'}</th>
              </tr>
            </thead>
            <tbody>
              {trades.toReversed().map((t, i) => (
                <tr key={i}>
                  <td className="left">{t.date.slice(0, 10)}</td>
                  <td className="left">{t.side}</td>
                  <td>{t.quantity.toLocaleString('en-US', { maximumFractionDigits: 2 })}</td>
                  <td>{t.price == null ? '—' : money(t.price, currency, 2)}</td>
                  <td className={t.pnl_pct == null ? 'label' : t.pnl_pct >= 0 ? 'up' : 'down'}>
                    {t.pnl_pct == null ? '—' : `${t.pnl_pct > 0 ? '+' : ''}${t.pnl_pct.toFixed(2)}%`}
                  </td>
                  <td className="left label">{(showStatus ? t.status : t.reason)?.replace(/_/g, ' ') ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  )
}
