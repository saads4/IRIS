"""
Portfolio Construction Expert Agent.

Holds a diversified ETF basket with max-Sharpe (mean-variance) weights. The
weights are re-optimised every quarter using only the preceding year of
returns; Black-Litterman equilibrium weights are reported for comparison.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.agents.expert.base import BaseExpertAgent
from app.algorithms.portfolio.black_litterman import black_litterman_weights
from app.algorithms.portfolio.mean_variance import max_sharpe_weights
from app.data.loader import market_defaults
from app.nlp.schema import AgentResult, StrategySpec
from app.utils.logger import get_logger

log = get_logger(__name__)

LOOKBACK = 252
REBALANCE_EVERY = 63


class PortfolioAgent(BaseExpertAgent):
    name = "Portfolio Const."

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        closes = {}
        for ticker in market_defaults(spec.data_provider)["basket"]:
            try:
                closes[ticker] = self._load(ticker, spec)["Close"]
            except ValueError as e:
                log.warning(f"[{self.name}] Leaving out {ticker}: {e}")
        if len(closes) < 2:
            raise ValueError("Could not load enough assets to build a portfolio")

        prices = pd.DataFrame(closes).dropna()
        if len(prices) < 2:
            raise ValueError("The portfolio assets share no price history in this period")
        returns = prices.pct_change().dropna().to_numpy()
        n = len(closes)
        cost = spec.commission_pct + spec.slippage_pct

        target = np.full(n, 1 / n)
        weights = np.zeros(n)
        equity = float(spec.initial_capital)
        curve = []
        for i in range(len(prices)):
            if i > 0:
                grown = weights * (1 + returns[i - 1])
                equity *= 1 + weights @ returns[i - 1]
                weights = grown / grown.sum()          # weights drift with prices
            if i % REBALANCE_EVERY == 0:
                if i >= REBALANCE_EVERY:
                    past = returns[max(0, i - LOOKBACK):i]
                    target = max_sharpe_weights(past.mean(axis=0) * 252, np.cov(past.T) * 252, rf=0.04)
                equity *= 1 - np.abs(target - weights).sum() * cost
                weights = target.copy()
            curve.append(round(equity, 2))

        recent_cov = np.cov(returns[-LOOKBACK:].T) * 252 if len(returns) > n else np.eye(n)
        bl = black_litterman_weights(cov_matrix=recent_cov, weights_mkt=np.full(n, 1 / n), rf=0.04)
        metrics = {f"mvo_w_{t}": round(float(w), 4) for t, w in zip(closes, target)}
        metrics |= {f"bl_w_{t}": round(float(w), 4) for t, w in zip(closes, bl)}
        return AgentResult(agent_name=self.name, equity_curve=curve, dates=self._dates(prices), metrics=metrics)
