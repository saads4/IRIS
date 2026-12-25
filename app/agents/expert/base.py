"""Shared behaviour of the expert benchmark agents."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

import numpy as np
import pandas as pd

from app.data import loader
from app.nlp.schema import AgentResult, StrategySpec
from app.utils.logger import get_logger

log = get_logger(__name__)


def simulate_exposure(
    close: np.ndarray, dates: list[str], target: np.ndarray, spec: StrategySpec,
    rebalance_band: float = 0.0,
) -> tuple[list[float], list[dict]]:
    """
    Equity curve of holding `target[i]` (-1 = fully short, 0 = flat, +1 = fully
    long) from the close of bar i onwards. Every change in exposure pays the
    same commission and slippage as the trader's strategy.

    rebalance_band: ignore size changes smaller than this (entries and exits
    always execute).
    """
    cost = spec.commission_pct + spec.slippage_pct
    equity, held, entry_price = float(spec.initial_capital), 0.0, 0.0
    curve: list[float] = []
    trades: list[dict] = []

    def record(i: int, side: str, size: float, pnl: float | None) -> None:
        trades.append({
            "date": dates[i], "side": side, "price": round(float(close[i]), 2),
            "quantity": round(equity * abs(size) / close[i], 4),
            "pnl_pct": None if pnl is None else round(pnl * 100, 2),
        })

    for i in range(len(close)):
        if i > 0:
            equity *= 1 + held * (close[i] / close[i - 1] - 1)
        want = float(target[i])
        crosses_zero = np.sign(want) != np.sign(held)
        if crosses_zero or abs(want - held) > rebalance_band:
            if crosses_zero and held != 0:
                pnl = np.sign(held) * (close[i] / entry_price - 1)
                record(i, "SELL" if held > 0 else "COVER", held, float(pnl))
            equity *= 1 - abs(want - held) * cost
            if crosses_zero and want != 0:
                record(i, "BUY" if want > 0 else "SHORT", want, None)
                entry_price = close[i]
            held = want
        curve.append(round(equity, 2))
    return curve, trades


class BaseExpertAgent(ABC):
    name: str = "BaseExpert"
    # Set to a reason when the expert's curve is a model output, not something tradable.
    automation_blocker: str | None = None

    def run(self, spec: StrategySpec) -> AgentResult:
        t0 = time.time()
        try:
            result = self._simulate(spec)
            result.agent_name = self.name
        except Exception as e:
            log.error(f"[{self.name}] {type(e).__name__}: {e}", exc_info=not isinstance(e, ValueError))
            result = AgentResult(agent_name=self.name, error=str(e))
        result.elapsed_seconds = round(time.time() - t0, 2)
        return result

    @abstractmethod
    def _simulate(self, spec: StrategySpec) -> AgentResult:
        """Return an AgentResult with equity_curve, dates, trade_log and metrics."""

    @staticmethod
    def _load(ticker: str, spec: StrategySpec) -> pd.DataFrame:
        df = loader.load_ohlcv(ticker, spec.start_date, spec.end_date, data_provider=spec.data_provider)
        if len(df) < 2:
            raise ValueError(f"Not enough price history for {ticker}")
        return df

    @staticmethod
    def _dates(df: pd.DataFrame) -> list[str]:
        return [str(d.date()) for d in df.index]
