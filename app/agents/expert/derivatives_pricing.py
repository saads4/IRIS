"""
Derivatives & Pricing Expert Agent.

Buys a one-month at-the-money call each month, priced with Black-Scholes at
trailing realised volatility, and delta-hedges it daily. Profits when the
asset moves more than its recent volatility implied. An American put priced
on a binomial tree is reported alongside.
"""
from __future__ import annotations

import numpy as np

from app.agents.expert.base import BaseExpertAgent
from app.algorithms.pricing.binomial_tree import binomial_price
from app.algorithms.pricing.black_scholes import bsm_greeks, bsm_price
from app.nlp.schema import AgentResult, StrategySpec

RATE = 0.04
EXPIRY_DAYS = 21
VOL_WINDOW = 63


class DerivativesPricingAgent(BaseExpertAgent):
    name = "Derivatives"
    automation_blocker = (
        "The Derivatives expert is valued with model option prices; IRIS has no option quotes to trade against."
    )

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        df = self._load(spec.asset, spec)
        close, dates = df["Close"].to_numpy(), self._dates(df)
        n = len(close)
        if n <= EXPIRY_DAYS + 1:
            raise ValueError(f"The options simulation needs more than {EXPIRY_DAYS + 1} trading days")
        returns = np.diff(close) / close[:-1]
        cost = spec.commission_pct + spec.slippage_pct

        equity = float(spec.initial_capital)
        curve = [round(equity, 2)] * EXPIRY_DAYS      # wait for a volatility estimate
        trades: list[dict] = []
        first_greeks: dict[str, float] | None = None

        for i in range(EXPIRY_DAYS, n):
            if i > EXPIRY_DAYS:
                days_left = EXPIRY_DAYS - (i - EXPIRY_DAYS - 1) % EXPIRY_DAYS - 1
                spot = close[i]
                value = bsm_price(spot, strike, days_left / 252, RATE, sigma)      # intrinsic at expiry
                carry = (delta * close[i - 1] - option) * RATE / 252
                pnl = (value - option) - delta * (spot - close[i - 1]) + carry
                new_delta = bsm_greeks(spot, strike, days_left / 252, RATE, sigma)["delta"] if days_left else 0.0
                pnl -= abs(new_delta - delta) * spot * cost
                equity += units * pnl
                option, delta = value, new_delta

            if (i - EXPIRY_DAYS) % EXPIRY_DAYS == 0:
                # Close the expired cycle and open the next at-the-money call
                cycle_pnl = equity / cycle_start - 1 if first_greeks else None
                strike = close[i]
                sigma = max(float(np.std(returns[max(0, i - VOL_WINDOW):i], ddof=1)) * np.sqrt(252), 0.01)
                units = equity / strike
                option = bsm_price(strike, strike, EXPIRY_DAYS / 252, RATE, sigma)
                greeks = bsm_greeks(strike, strike, EXPIRY_DAYS / 252, RATE, sigma)
                delta = greeks["delta"]
                equity -= units * delta * strike * cost
                cycle_start = equity
                first_greeks = first_greeks or greeks
                trades.append({
                    "date": dates[i], "side": "ROLL", "price": round(float(strike), 2),
                    "quantity": round(units, 4),
                    "pnl_pct": None if cycle_pnl is None else round(cycle_pnl * 100, 2),
                })
            curve.append(round(equity, 2))

        american_put = binomial_price(
            S=close[-1], K=close[-1], T=EXPIRY_DAYS / 252, r=RATE, sigma=sigma,
            option_type="put", exercise="american", n_steps=100,
        )
        return AgentResult(
            agent_name=self.name, equity_curve=curve, dates=dates, trade_log=trades,
            metrics={
                "option_type": "ATM call, delta-hedged",
                "last_vol_used": round(sigma, 4),
                **{f"entry_{name}": value for name, value in first_greeks.items()},
                "am_put_binomial": round(american_put, 4),
            },
        )
