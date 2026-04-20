import { NavLink } from 'react-router-dom'
import { BarChart3, Clock, Settings, Activity, Globe, TrendingUp } from 'lucide-react'
import { useIRISStore } from '../store/irisStore'
import type { DataProvider } from '../store/irisStore'

function getInitials(email: string): string {
  const parts = email.split('@')[0].split(/[._-]/)
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase()
  return email.slice(0, 2).toUpperCase()
}

export default function TopNavigation() {
  const currentUser    = useIRISStore((s) => s.currentUser)
  const backendAlive   = useIRISStore((s) => s.backendAlive)
  const dataProvider   = useIRISStore((s) => s.dataProvider)
  const setDataProvider = useIRISStore((s) => s.setDataProvider)

  const displayEmail = currentUser?.email ?? '—'
  const displayName  = currentUser?.email
    ? currentUser.email.split('@')[0].replace(/[._-]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
    : 'IRIS User'
  const initials = currentUser?.email ? getInitials(currentUser.email) : '?'

  const isAngel    = dataProvider === 'angelone'
  const isYFinance = dataProvider === 'yfinance'

  const toggleProvider = (p: DataProvider) => {
    if (p !== dataProvider) setDataProvider(p)
  }

  return (
    <div className="top-navigation">
      <div className="nav-brand">
        <Activity size={20} className="brand-icon" />
        <span className="brand-text">IRIS</span>
      </div>

      <nav className="nav-menu">
        <NavLink to="/" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
          <BarChart3 size={16} />
          <span>Strategy Views</span>
        </NavLink>

        <NavLink to="/history" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
          <Clock size={16} />
          <span>History</span>
        </NavLink>

        <NavLink to="/settings" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
          <Settings size={16} />
          <span>Settings</span>
        </NavLink>
      </nav>

      {/* ── Data Provider Mode Toggle ── */}
      <div className="mode-toggle-wrapper">
        <span className="mode-toggle-label">Data Source</span>
        <div className="mode-toggle">
          {/* Sliding pill indicator */}
          <div className={`mode-toggle-pill ${isYFinance ? 'mode-pill-right' : 'mode-pill-left'}`} />

          <button
            id="mode-btn-angelone"
            className={`mode-btn ${isAngel ? 'mode-btn-active' : ''}`}
            onClick={() => toggleProvider('angelone')}
            title="Angel One SmartAPI — Indian NSE/BSE markets (real-time, requires credentials)"
          >
            <TrendingUp size={13} />
            <span>Angel One</span>
          </button>

          <button
            id="mode-btn-yfinance"
            className={`mode-btn ${isYFinance ? 'mode-btn-active' : ''}`}
            onClick={() => toggleProvider('yfinance')}
            title="Yahoo Finance (yfinance) — Global & US stocks (free, no auth required)"
          >
            <Globe size={13} />
            <span>YFinance</span>
          </button>
        </div>

        {/* Current mode badge */}
        <span className={`mode-badge ${isAngel ? 'badge-angel' : 'badge-yf'}`}>
          {isAngel ? '🇮🇳 NSE/BSE' : '🌐 Global'}
        </span>
      </div>

      {/* Backend alive indicator */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginRight: '16px' }}>
        <span style={{
          width: 8, height: 8, borderRadius: '50%',
          background: backendAlive ? 'var(--accent-green)' : 'var(--accent-red)',
          boxShadow: backendAlive ? '0 0 6px var(--accent-green)' : '0 0 6px var(--accent-red)',
          display: 'inline-block',
        }} />
        <span style={{ fontSize: 11, color: 'var(--text2)', fontFamily: 'var(--mono)' }}>
          {backendAlive ? 'Connected' : 'Offline'}
        </span>
      </div>

      <div className="nav-user">
        <div className="user-avatar">
          <span>{initials}</span>
        </div>
        <div className="user-info">
          <div className="user-name">{displayName}</div>
          <div className="user-email">{displayEmail}</div>
        </div>
      </div>

      <style>{`
        .top-navigation {
          height: 60px;
          background: var(--surface);
          border-bottom: 1px solid var(--border2);
          display: flex;
          align-items: center;
          padding: 0 24px;
          gap: 0;
          flex-shrink: 0;
        }

        .nav-brand {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-right: 48px;
        }

        .brand-icon {
          color: var(--teal);
          animation: pulse 2.4s ease-in-out infinite;
        }

        .brand-text {
          font-family: var(--mono);
          font-size: 18px;
          font-weight: 700;
          color: var(--teal);
          letter-spacing: 0.12em;
        }

        .nav-menu {
          display: flex;
          gap: 8px;
          flex: 1;
        }

        .nav-item {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 10px 16px;
          border-radius: 8px;
          font-size: 14px;
          font-weight: 500;
          color: var(--text2);
          text-decoration: none;
          transition: all 0.2s ease;
          position: relative;
        }

        .nav-item:hover { color: var(--text); background: var(--hover); }

        .nav-item.active {
          color: var(--teal);
          background: var(--teal-lo);
        }

        .nav-item.active::after {
          content: '';
          position: absolute;
          bottom: -1px;
          left: 50%;
          transform: translateX(-50%);
          width: 20px;
          height: 2px;
          background: var(--teal);
          border-radius: 1px;
        }

        /* ── Mode Toggle ── */
        .mode-toggle-wrapper {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-right: 16px;
          flex-shrink: 0;
        }

        .mode-toggle-label {
          font-size: 10px;
          font-weight: 600;
          text-transform: uppercase;
          letter-spacing: 0.08em;
          color: var(--text2);
          font-family: var(--mono);
          white-space: nowrap;
        }

        .mode-toggle {
          position: relative;
          display: flex;
          align-items: center;
          background: var(--raised);
          border: 1px solid var(--border2);
          border-radius: 10px;
          padding: 3px;
          gap: 0;
          box-shadow: inset 0 1px 3px rgba(0,0,0,0.25);
        }

        .mode-toggle-pill {
          position: absolute;
          top: 3px;
          height: calc(100% - 6px);
          width: calc(50% - 3px);
          border-radius: 7px;
          transition: left 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
                      background 0.25s ease;
          pointer-events: none;
          z-index: 0;
        }

        .mode-pill-left {
          left: 3px;
          background: linear-gradient(135deg, #f0a500 0%, #e08c00 100%);
          box-shadow: 0 2px 8px rgba(240,165,0,0.35);
        }

        .mode-pill-right {
          left: calc(50%);
          background: linear-gradient(135deg, #00e5c3 0%, #00bfa5 100%);
          box-shadow: 0 2px 8px rgba(0,229,195,0.35);
        }

        .mode-btn {
          position: relative;
          z-index: 1;
          display: flex;
          align-items: center;
          gap: 5px;
          padding: 5px 12px;
          border-radius: 7px;
          border: none;
          background: transparent;
          cursor: pointer;
          font-size: 12px;
          font-weight: 600;
          font-family: var(--mono);
          color: var(--text2);
          transition: color 0.2s ease;
          white-space: nowrap;
          min-width: 90px;
          justify-content: center;
        }

        .mode-btn:hover { color: var(--text); }

        .mode-btn-active {
          color: var(--bg) !important;
        }

        .mode-badge {
          font-size: 10px;
          font-weight: 600;
          padding: 2px 8px;
          border-radius: 20px;
          font-family: var(--mono);
          letter-spacing: 0.04em;
          white-space: nowrap;
          transition: all 0.25s ease;
        }

        .badge-angel {
          background: rgba(240,165,0,0.15);
          color: #f0a500;
          border: 1px solid rgba(240,165,0,0.3);
        }

        .badge-yf {
          background: rgba(0,229,195,0.12);
          color: var(--teal);
          border: 1px solid rgba(0,229,195,0.25);
        }

        .nav-user {
          display: flex;
          align-items: center;
          gap: 12px;
          padding: 8px 12px;
          border-radius: 8px;
          background: var(--raised);
          border: 1px solid var(--border2);
          cursor: pointer;
          transition: all 0.2s ease;
        }

        .nav-user:hover { background: var(--hover); border-color: var(--border); }

        .user-avatar {
          width: 36px;
          height: 36px;
          border-radius: 50%;
          background: linear-gradient(135deg, var(--teal), var(--teal-md));
          display: flex;
          align-items: center;
          justify-content: center;
          color: var(--bg);
          font-weight: 600;
          font-size: 12px;
          font-family: var(--mono);
        }

        .user-info { display: flex; flex-direction: column; gap: 2px; }

        .user-name {
          font-size: 13px;
          font-weight: 600;
          color: var(--text);
          font-family: var(--mono);
        }

        .user-email {
          font-size: 11px;
          color: var(--text2);
          font-family: var(--mono);
        }

        @media (max-width: 1024px) {
          .mode-toggle-label { display: none; }
          .mode-badge { display: none; }
        }

        @media (max-width: 768px) {
          .top-navigation { padding: 0 16px; height: 56px; }
          .nav-brand { margin-right: 24px; }
          .brand-text { font-size: 16px; }
          .nav-item { padding: 8px 12px; font-size: 13px; }
          .nav-item span { display: none; }
          .user-info { display: none; }
          .nav-user { padding: 6px; }
          .user-avatar { width: 32px; height: 32px; font-size: 11px; }
          .mode-btn span { display: none; }
          .mode-btn { min-width: 32px; padding: 5px 8px; }
        }

        @keyframes pulse {
          0%, 100% { opacity: 1; transform: scale(1); }
          50% { opacity: 0.3; transform: scale(0.7); }
        }
      `}</style>
    </div>
  )
}
