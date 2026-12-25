"""
Performance metrics: Sharpe, Sortino, max_drawdown, CAGR, win_rate, Calmar.
"""
from typing import Any, Dict, List

import numpy as np

from app.nlp.schema import TearsheetMetrics


def _returns(equity_curve: List[float]) -> np.ndarray:
    eq = np.array(equity_curve, dtype=float)
    returns = np.diff(eq) / eq[:-1]
    return returns[np.isfinite(returns)]


def sharpe(equity_curve: List[float], rf: float = 0.04) -> float:
    rets = _returns(equity_curve)
    if len(rets) < 2:
        return 0.0
    excess = rets - rf / 252
    std = np.std(excess, ddof=1)
    if std < 1e-12:       # flat curve
        return 0.0
    return float(np.mean(excess) / std * np.sqrt(252))


def sortino(equity_curve: List[float], rf: float = 0.04) -> float:
    rets = _returns(equity_curve)
    if len(rets) < 2:
        return 0.0
    excess = rets - rf / 252
    # Downside deviation: root mean square of the shortfalls over all days
    downside = np.sqrt(np.mean(np.minimum(excess, 0) ** 2))
    if downside == 0:
        return 0.0
    return float(np.mean(excess) / downside * np.sqrt(252))


def max_drawdown(equity_curve: List[float]) -> float:
    eq = np.array(equity_curve, dtype=float)
    if len(eq) < 2:
        return 0.0
    rolling_max = np.maximum.accumulate(eq)
    dd = (eq - rolling_max) / rolling_max
    return float(np.min(dd))


def cagr(equity_curve: List[float], years: float) -> float:
    if len(equity_curve) < 2 or years <= 0:
        return 0.0
    start = equity_curve[0]
    end = equity_curve[-1]
    if start <= 0:
        return 0.0
    if end <= 0:
        return -1.0
    return float((end / start) ** (1 / years) - 1)


def _closed_trades(trade_log: List[Dict]) -> List[Dict]:
    """Entries that closed a position, whatever their side (SELL, COVER, ROLL)."""
    return [t for t in trade_log if t.get("pnl_pct") is not None]


def win_rate(trade_log: List[Dict]) -> float:
    closed = _closed_trades(trade_log)
    if not closed:
        return 0.0
    return sum(t["pnl_pct"] > 0 for t in closed) / len(closed)


def volatility_annualised(equity_curve: List[float]) -> float:
    rets = _returns(equity_curve)
    if len(rets) < 2:
        return 0.0
    return float(np.std(rets, ddof=1) * np.sqrt(252))


def compute_metrics(
    equity_curve: List[float],
    trade_log: List[Dict],
    years: float,
    rf: float = 0.04,
) -> TearsheetMetrics:
    if not equity_curve or equity_curve[0] == 0:
        return TearsheetMetrics()

    s = sharpe(equity_curve, rf)
    so = sortino(equity_curve, rf)
    md = max_drawdown(equity_curve)
    c = cagr(equity_curve, years)
    wr = win_rate(trade_log)
    vol = volatility_annualised(equity_curve)
    total_ret = (equity_curve[-1] - equity_curve[0]) / equity_curve[0] if equity_curve[0] > 0 else 0
    calmar = c / abs(md) if md != 0 else 0.0
    trade_count = len(_closed_trades(trade_log))

    return TearsheetMetrics(
        sharpe=round(s, 3),
        sortino=round(so, 3),
        max_drawdown=round(md, 4),
        win_rate=round(wr, 4),
        cagr=round(c, 4),
        calmar=round(calmar, 3),
        total_return=round(total_ret, 4),
        volatility=round(vol, 4),
        trade_count=trade_count,
    )
