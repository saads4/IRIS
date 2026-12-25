"""
Market Microstructure Expert Agent.

A 2-state hidden Markov model labels each day bull or bear from trailing
returns; the asset is held only in bull regimes. VWAP is reported as an
execution-quality measure.
"""
from __future__ import annotations

import numpy as np

from app.agents.expert.base import BaseExpertAgent, simulate_exposure
from app.algorithms.microstructure.hmm import RegimeHMM
from app.algorithms.microstructure.vwap_twap import arrival_cost, vwap
from app.nlp.schema import AgentResult, StrategySpec

WINDOW = 60       # trailing days the regime model sees
REFIT_EVERY = 10  # days between model refits


def _bull_days(returns: np.ndarray, n: int) -> np.ndarray:
    """bull[i] uses returns up to and including the one ending at close i."""
    bull = np.zeros(n, dtype=bool)
    hmm: RegimeHMM | None = None
    for i in range(WINDOW, n):
        window = returns[i - WINDOW:i]
        try:
            if hmm is None or (i - WINDOW) % REFIT_EVERY == 0:
                hmm = RegimeHMM(n_states=2, n_iter=50, random_state=42).fit(window)
            bull[i] = hmm.predict(window)[-1] == RegimeHMM.BULL
        except ValueError:            # degenerate window, e.g. constant prices
            hmm = None
            bull[i] = bull[i - 1]
    return bull


class MicrostructureAgent(BaseExpertAgent):
    name = "Microstructure"

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        df = self._load(spec.asset, spec)
        if len(df) <= WINDOW:
            raise ValueError(f"Regime detection needs more than {WINDOW} trading days")
        close, volume = df["Close"].to_numpy(), df["Volume"].to_numpy()
        dates = self._dates(df)
        returns = np.diff(close) / close[:-1]

        bull = _bull_days(returns, len(close))
        equity, trades = simulate_exposure(close, dates, bull.astype(float), spec)

        vwap_series = vwap(close, volume, window=20)
        entries = [i for i in range(1, len(bull)) if bull[i] and not bull[i - 1]]
        entry_vs_vwap = [arrival_cost([close[i]], [1.0], vwap_series[i]) for i in entries]
        stats = RegimeHMM(n_states=2, n_iter=50, random_state=42).fit(returns).regime_stats(returns)

        return AgentResult(
            agent_name=self.name, equity_curve=equity, dates=dates, trade_log=trades,
            metrics={
                "bull_regime_pct": round(float(bull.mean()), 4),
                "regime_switches": int(np.sum(bull[1:] != bull[:-1])),
                "bull_mean_return_ann": stats["bull"]["mean_return"],
                "bear_mean_return_ann": stats["bear"]["mean_return"],
                "bull_volatility_ann": stats["bull"]["volatility"],
                "bear_volatility_ann": stats["bear"]["volatility"],
                "avg_entry_vs_vwap_bps": round(float(np.mean(entry_vs_vwap)), 1) if entry_vs_vwap else None,
            },
        )
