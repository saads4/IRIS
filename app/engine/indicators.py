"""Turns StrategySpec conditions into per-bar boolean signals."""
from __future__ import annotations

import operator
from typing import Any

import numpy as np
import pandas as pd

from app.nlp.schema import StrategySpec, TradeCondition
from app.signals import atr, bollinger_bands, ema, macd, obv, rolling_vwap, rsi, sma, stochastic

# Evaluated against the open position rather than the price series
POSITION_INDICATORS = {"POSITION_PNL", "TRAILING_STOP"}
OPERATORS = {">", "<", ">=", "<=", "=", "crosses_above", "crosses_below"}
_COMPARE = {">": operator.gt, "<": operator.lt, ">=": operator.ge, "<=": operator.le,
            "=": lambda a, b: np.isclose(a, b)}


def _macd(df, p):
    return macd(df["Close"], p.get("fast", 12), p.get("slow", 26), p.get("signal", 9))


def _bollinger(df, p):
    return bollinger_bands(df["Close"], p.get("window", 20), p.get("n_std", 2))


def _bollinger_width(df, p):
    upper, middle, lower = _bollinger(df, p)
    return (upper - lower) / middle


_INDICATORS = {
    "PRICE": lambda df, p: df["Close"],
    "SMA": lambda df, p: sma(df["Close"], p.get("window", 20)),
    "EMA": lambda df, p: ema(df["Close"], p.get("window", p.get("span", 20))),
    "RSI": lambda df, p: rsi(df["Close"], p.get("period", 14)),
    "MACD": lambda df, p: _macd(df, p)[2],
    "MACD_LINE": lambda df, p: _macd(df, p)[0],
    "MACD_SIGNAL": lambda df, p: _macd(df, p)[1],
    "ATR": lambda df, p: atr(df["High"], df["Low"], df["Close"], p.get("period", 14)),
    "STOCHASTIC": lambda df, p: stochastic(df["High"], df["Low"], df["Close"], p.get("period", 14))[0],
    "BOLLINGER_UPPER": lambda df, p: _bollinger(df, p)[0],
    "BOLLINGER_LOWER": lambda df, p: _bollinger(df, p)[2],
    "BOLLINGER_WIDTH": _bollinger_width,
    "VWAP": lambda df, p: rolling_vwap(df["High"], df["Low"], df["Close"], df["Volume"], p.get("window", 20)),
    "OBV": lambda df, p: obv(df["Close"], df["Volume"]),
}
SUPPORTED_INDICATORS = set(_INDICATORS)


def _series(df: pd.DataFrame, name: str, params: dict[str, Any]) -> np.ndarray:
    try:
        compute = _INDICATORS[name.upper()]
    except KeyError:
        raise ValueError(f"Unsupported indicator: {name}")
    return compute(df, params).to_numpy(dtype=float)


def _condition_signal(df: pd.DataFrame, cond: TradeCondition) -> np.ndarray:
    lhs = _series(df, cond.indicator, cond.params)
    if isinstance(cond.value, dict):
        rhs = _series(df, cond.value["indicator"], cond.value.get("params", {}))
    else:
        rhs = np.full(len(df), float(cond.value))

    # Comparisons with NaN (indicator warm-up) are False.
    if cond.operator in _COMPARE:
        return _COMPARE[cond.operator](lhs, rhs)
    prev_l, prev_r = np.roll(lhs, 1), np.roll(rhs, 1)
    if cond.operator == "crosses_above":
        signal = (prev_l <= prev_r) & (lhs > rhs)
    elif cond.operator == "crosses_below":
        signal = (prev_l >= prev_r) & (lhs < rhs)
    else:
        raise ValueError(f"Unsupported operator: {cond.operator}")
    signal[0] = False
    return signal


def _combine(signals: list[np.ndarray], logic: str, n: int) -> np.ndarray:
    if not signals:
        return np.zeros(n, dtype=bool)
    return (np.logical_and if logic == "all" else np.logical_or).reduce(signals)


class SignalEvaluator:
    """Pre-computes every indicator once, then answers entry/exit per bar."""

    def __init__(self, spec: StrategySpec, data: pd.DataFrame):
        self.buy_and_hold = not spec.entry_conditions
        n = len(data)
        self._entry = _combine([_condition_signal(data, c) for c in spec.entry_conditions], spec.entry_logic, n)
        self._exit = _combine(
            [_condition_signal(data, c) for c in spec.exit_conditions if c.indicator not in POSITION_INDICATORS],
            spec.exit_logic, n)
        self._stops = [c for c in spec.exit_conditions if c.indicator in POSITION_INDICATORS]

    def should_enter(self, i: int) -> bool:
        return bool(self._entry[i])

    def exit_reason(self, i: int, price: float, avg_cost: float, peak: float) -> str | None:
        for stop in self._stops:
            if stop.indicator == "POSITION_PNL":
                measured = price / avg_cost - 1
                reason = "stop_loss" if stop.value < 0 else "take_profit"
            else:
                measured = 1 - price / max(peak, avg_cost)
                reason = "trailing_stop"
            compare = _COMPARE.get(stop.operator)
            if compare is None:
                raise ValueError(f"Operator {stop.operator} cannot be used with {stop.indicator}")
            if compare(measured, stop.value):
                return reason
        return "signal" if self._exit[i] else None
