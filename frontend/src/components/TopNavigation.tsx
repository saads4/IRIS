import { NavLink } from 'react-router-dom'
import { useIRISStore } from '../store/irisStore'

const TABS = [['/', 'Lab'], ['/history', 'History'], ['/paper-trading', 'Paper Trading'], ['/settings', 'Settings']]

export default function TopNavigation() {
  const backendAlive = useIRISStore((s) => s.backendAlive)
  const provider = useIRISStore((s) => s.dataProvider)
  const setDataProvider = useIRISStore((s) => s.setDataProvider)

  return (
    <header className="topbar">
      <span className="brand">IRIS</span>
      <nav className="flex">
        {TABS.map(([to, label]) => (
          <NavLink key={to} to={to} className={({ isActive }) => `tab ${isActive ? 'active' : ''}`}>{label}</NavLink>
        ))}
      </nav>
      <div className="topbar-right">
        <div className="segmented" role="group" aria-label="Data source">
          <button className="btn btn-sm" aria-pressed={provider === 'angelone'} onClick={() => setDataProvider('angelone')}
            title="NSE/BSE. Needs Angel One credentials in .env">Angel One</button>
          <button className="btn btn-sm" aria-pressed={provider === 'yfinance'} onClick={() => setDataProvider('yfinance')}
            title="US, global and .NS/.BO symbols. No credentials needed">YFinance</button>
        </div>
        <span className={backendAlive ? 'up' : 'down'}>{backendAlive ? 'ONLINE' : 'OFFLINE'}</span>
      </div>
    </header>
  )
}
