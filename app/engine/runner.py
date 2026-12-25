"""BacktestRunner: bar-by-bar, long-only simulation of a StrategySpec."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from app.engine.event import Fill
from app.engine.friction import FrictionModel
from app.engine.indicators import SignalEvaluator
from app.engine.portfolio import Portfolio
from app.nlp.schema import StrategySpec
from app.utils.logger import get_logger

log = get_logger(__name__)


class BacktestRunner:
    """
    Signals are evaluated on each close and filled at that close plus friction.

    trade_from    : first bar index allowed to trade; earlier bars only warm up
                    the indicators and are not part of the returned curve.
    close_at_end  : sell any open position on the last bar (backtests do, live
                    paper simulations do not).
    """

    def __init__(self, spec: StrategySpec, data: pd.DataFrame, *,
                 trade_from: int = 0, close_at_end: bool = True):
        self.spec = spec
        self.data = data
        self.trade_from = trade_from
        self.close_at_end = close_at_end
        self.friction = FrictionModel(spec.commission_pct, spec.slippage_pct)
        self.portfolio = Portfolio(initial_capital=spec.initial_capital)
        self.trade_log: List[Dict[str, Any]] = []

    def _buy(self, date: str, price: float) -> None:
        budget = self.portfolio.cash * min(self.spec.max_position_pct, 1.0)
        # Size so that price, slippage and commission together fit the budget.
        unit_cost = price * (1 + self.friction.slippage_pct) * (1 + self.friction.commission_pct)
        quantity = budget / unit_cost
        fill_price, commission, slippage = self.friction.apply(price, quantity, "BUY")
        self.portfolio.apply_fill(Fill(date, self.spec.asset, "BUY", quantity, fill_price, commission, slippage))
        self.trade_log.append({
            "date": date, "side": "BUY", "price": round(fill_price, 2),
            "quantity": round(quantity, 4), "pnl_pct": None, "reason": "signal",
        })

    def _sell(self, date: str, price: float, reason: str) -> None:
        position = self.portfolio.positions[self.spec.asset]
        quantity, avg_cost = position.quantity, position.avg_cost
        fill_price, commission, slippage = self.friction.apply(price, quantity, "SELL")
        self.portfolio.apply_fill(Fill(date, self.spec.asset, "SELL", quantity, fill_price, commission, slippage))
        self.trade_log.append({
            "date": date, "side": "SELL", "price": round(fill_price, 2),
            "quantity": round(quantity, 4),
            "pnl_pct": round((fill_price / avg_cost - 1) * 100, 2), "reason": reason,
        })

    def run(self) -> tuple[List[float], List[str], List[Dict]]:
        ticker = self.spec.asset
        closes = self.data["Close"].to_numpy(dtype=float)
        dates = [str(d.date()) for d in self.data.index]
        signals = SignalEvaluator(self.spec, self.data)

        equity_curve: List[float] = []
        peak = 0.0
        for i in range(self.trade_from, len(closes)):
            price = closes[i]
            if self.portfolio.in_position(ticker):
                peak = max(peak, price)
                reason = signals.exit_reason(i, price, self.portfolio.positions[ticker].avg_cost, peak)
                if reason:
                    self._sell(dates[i], price, reason)
            elif signals.should_enter(i) or (signals.buy_and_hold and i == self.trade_from):
                self._buy(dates[i], price)
                peak = price
            equity_curve.append(round(self.portfolio.mark_to_market({ticker: price}), 2))

        if self.close_at_end and self.portfolio.in_position(ticker):
            self._sell(dates[-1], closes[-1], "end_of_period")
            equity_curve[-1] = round(self.portfolio.cash, 2)

        return equity_curve, dates[self.trade_from:], self.trade_log
