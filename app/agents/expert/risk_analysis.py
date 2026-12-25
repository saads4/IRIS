"""
Risk Analysis Expert Agent.

Holds the asset, but scales the position down whenever GARCH(1,1) volatility
rises above a 15% annual target. A Monte Carlo (GBM) simulation of the asset
supplies VaR, CVaR and the percentile bands shown in the UI.
"""
from __future__ import annotations

import numpy as np

from app.agents.expert.base import BaseExpertAgent, simulate_exposure
from app.algorithms.risk.garch import EGARCHModel, GARCHModel
from app.algorithms.risk.monte_carlo import (
    annualised_return_distribution,
    cvar,
    simulate_gbm_paths,
    value_at_risk,
)
from app.nlp.schema import AgentResult, StrategySpec

TARGET_VOL = 0.15
MC_STEPS = 100    # GBM is exact at any step size, so a coarse grid is enough


class RiskAnalysisAgent(BaseExpertAgent):
    name = "Risk Analysis"

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        df = self._load(spec.asset, spec)
        close, dates = df["Close"].to_numpy(), self._dates(df)
        returns = np.diff(close) / close[:-1]
        n = len(close)

        # Volatility known at each close, using standard parameters so that
        # position sizes never depend on later data.
        variance = GARCHModel().conditional_variance(returns)
        exposure = np.minimum(1.0, TARGET_VOL / np.sqrt(np.maximum(variance, 1e-12) * 252))
        equity, trades = simulate_exposure(close, dates, exposure, spec, rebalance_band=0.1)

        # Risk statistics describe the whole period, so here the model is fitted to it.
        garch = GARCHModel().fit(returns)
        egarch = EGARCHModel().fit(returns)
        mu = float(np.mean(returns)) * 252
        steps = min(MC_STEPS, n - 1)
        paths = simulate_gbm_paths(
            S0=spec.initial_capital, mu=mu, sigma=garch.average_annualised_vol(n),
            n_days=steps, n_paths=spec.monte_carlo_paths, dt=(n - 1) / 252 / steps,
        )
        grid = np.linspace(0, n - 1, steps + 1)
        bands = [
            np.round(np.interp(np.arange(n), grid, band), 2).tolist()
            for band in np.percentile(paths, [5, 50, 95], axis=0)
        ]
        dist = annualised_return_distribution(paths, years=(n - 1) / 252)

        return AgentResult(
            agent_name=self.name, equity_curve=equity, dates=dates, trade_log=trades, paths=bands,
            metrics={
                "target_vol": TARGET_VOL,
                "avg_exposure": round(float(exposure.mean()), 4),
                "garch_vol_now": round(garch.forecast_annualised_vol(), 4),
                "egarch_vol_now": round(egarch.forecast_annualised_vol(), 4),
                "mu_annual": round(mu, 4),
                "monte_carlo_paths": spec.monte_carlo_paths,
                "var_95_pct": round(value_at_risk(paths) / spec.initial_capital, 4),
                "cvar_95_pct": round(cvar(paths) / spec.initial_capital, 4),
                "return_dist_p5": round(dist["p5"], 4),
                "return_dist_p50": round(dist["p50"], 4),
                "return_dist_p95": round(dist["p95"], 4),
            },
        )
