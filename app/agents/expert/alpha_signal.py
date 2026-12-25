"""
Alpha Generation & Signal Research Expert Agent.

A Kalman filter tracks the asset's hedge ratio against the market companion
(SPY, or NIFTY 50 in Angel One mode). The asset is bought when its spread is
unusually low, shorted when unusually high, and closed when the spread
reverts. Cointegration is reported alongside.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.agents.expert.base import BaseExpertAgent, simulate_exposure
from app.algorithms.alpha.kalman_filter import KalmanHedgeFilter
from app.algorithms.alpha.pairs_trading import cointegration_test, spread_zscore
from app.data.loader import market_defaults
from app.nlp.schema import AgentResult, StrategySpec

ENTRY_Z = 1.0


def _reversion_exposure(z: np.ndarray) -> np.ndarray:
    exposure = np.zeros(len(z))
    position = 0
    for i, score in enumerate(z):
        if (position == 1 and score >= 0) or (position == -1 and score <= 0):
            position = 0
        elif position == 0 and abs(score) > ENTRY_Z:
            position = -1 if score > 0 else 1
        exposure[i] = position
    return exposure


class AlphaSignalAgent(BaseExpertAgent):
    name = "Alpha / Signal"

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        companions = market_defaults(spec.data_provider)["companions"]
        companion = next(c for c in companions if c != spec.asset.upper())
        prices = pd.concat(
            [self._load(companion, spec)["Close"], self._load(spec.asset, spec)["Close"]],
            axis=1, keys=["companion", "asset"],
        ).dropna()
        if len(prices) < 40:
            raise ValueError("Pairs analysis needs at least 40 trading days of shared history")
        x, y = prices["companion"].to_numpy(), prices["asset"].to_numpy()
        dates = self._dates(prices)

        coint = cointegration_test(y, x)
        # Starting from the first observed ratio avoids a long artificial warm-up.
        kalman = KalmanHedgeFilter(process_noise=1e-4, obs_noise=1e-3, init_beta=y[0] / x[0]).fit(x, y)
        spread = kalman.spread(x, y)
        exposure = _reversion_exposure(spread_zscore(spread, window=30))
        equity, trades = simulate_exposure(y, dates, exposure, spec)

        return AgentResult(
            agent_name=self.name, equity_curve=equity, dates=dates, trade_log=trades,
            metrics={
                "paired_with": companion,
                "kalman_final_hedge": round(float(kalman.beta_history[-1]), 4),
                "ols_hedge_ratio": round(coint["hedge_ratio"], 4),
                "cointegration_pvalue": coint["pvalue"] if np.isfinite(coint["pvalue"]) else None,
                "cointegrated": bool(coint["cointegrated"]),
                "time_in_market": round(float(np.mean(exposure != 0)), 4),
            },
        )
