"""
Fixed Income & Rates Expert Agent.

Models a 10-year bond repriced along a simulated Vasicek short-rate path and
blends it with the actual return of a long-bond ETF. Because most of the
curve is simulated, it illustrates rate risk rather than real performance.
"""
from __future__ import annotations

import numpy as np

from app.agents.expert.base import BaseExpertAgent
from app.algorithms.fixed_income.duration_convexity import (
    convexity,
    dv01,
    make_bond_cashflows,
    modified_duration,
    price_from_yield,
)
from app.algorithms.fixed_income.short_rate_models import VasicekModel
from app.data.loader import market_defaults
from app.nlp.schema import AgentResult, StrategySpec

SIMULATED_WEIGHT = 0.6


class FixedIncomeAgent(BaseExpertAgent):
    name = "Fixed Income"
    automation_blocker = "The Fixed Income expert follows a simulated interest-rate path, so there is nothing to trade."

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        etf = market_defaults(spec.data_provider)["bond_etf"]
        df = self._load(etf, spec)
        close, dates = df["Close"].to_numpy(), self._dates(df)
        n = len(close)

        # Vasicek parameters (calibrated to typical values)
        r0      = 0.04   # initial short rate
        kappa   = 0.30   # mean-reversion speed
        theta   = 0.04   # long-run mean rate
        sigma_r = 0.01   # rate volatility

        # ── Vasicek rate simulation via algorithm library ─────────────────
        vasicek = VasicekModel(kappa=kappa, theta=theta, sigma=sigma_r, r0=r0)
        # Simulate 1 path (n_paths=1) across n steps
        rate_paths = vasicek.simulate(T=n / 252, n_steps=n - 1, n_paths=1, seed=42)
        rates = rate_paths[0]

        # ── Build bond cash flows via algorithm library ───────────────────
        cashflows, times = make_bond_cashflows(
            par=1000.0, coupon_rate=0.04, maturity_years=10, freq=2
        )

        # ── Bond portfolio equity curve (Vasicek rates → bond prices) ────
        capital = spec.initial_capital
        equity = [capital]

        for i in range(1, n):
            bp_t   = price_from_yield(cashflows, times, rates[i])
            bp_tm1 = price_from_yield(cashflows, times, rates[i - 1])
            ret_bond = (bp_t - bp_tm1) / max(bp_tm1, 1e-6)

            # Blend with the bond ETF's actual return
            etf_ret = (close[i] - close[i - 1]) / max(close[i - 1], 1e-6)
            blended = SIMULATED_WEIGHT * ret_bond + (1 - SIMULATED_WEIGHT) * etf_ret
            equity.append(round(equity[-1] * (1 + blended), 2))

        # ── Risk analytics via algorithm library ─────────────────────────
        final_ytm   = float(rates[-1])
        mod_dur     = modified_duration(cashflows, times, final_ytm)
        dv01_val    = dv01(cashflows, times, final_ytm)
        conv        = convexity(cashflows, times, final_ytm)

        # Vasicek yield curve at 5 maturities
        maturities  = np.array([1.0, 2.0, 5.0, 10.0, 30.0])
        yield_curve = vasicek.yield_curve(r0, maturities).tolist()

        return AgentResult(
            agent_name=self.name, equity_curve=equity, dates=dates,
            metrics={
                "simulated_share_of_curve": SIMULATED_WEIGHT,
                "bond_etf": etf,
                "modified_duration": round(mod_dur, 4),
                "dv01": round(dv01_val, 6),
                "convexity": round(conv, 4),
                "final_rate": round(final_ytm, 4),
                "vasicek_kappa": kappa,
                "vasicek_theta": theta,
                "yield_curve_1y": round(yield_curve[0], 4),
                "yield_curve_5y": round(yield_curve[2], 4),
                "yield_curve_10y": round(yield_curve[3], 4),
            },
        )
