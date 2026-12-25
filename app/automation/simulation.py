"""
Local paper trading: a forward test that starts on the deployment date.

The account is recomputed from the deployment date on every sync, so it is
always consistent with the rules and with split-adjusted prices, and syncing
twice changes nothing.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np

from app.agents.expert import EXPERTS
from app.agents.trader_strategy import currency_of
from app.automation.market_clock import completed_bars
from app.data import loader
from app.engine.runner import BacktestRunner
from app.nlp.schema import StrategySpec

WARMUP_DAYS = 730      # history given to indicators and expert models


def forward_spec(spec: StrategySpec, deployed_on: date, today: date) -> StrategySpec:
    return spec.model_copy(update={
        "start_date": (deployed_on - timedelta(days=WARMUP_DAYS)).isoformat(),
        "end_date": today.isoformat(),
    })


def load_completed(spec: StrategySpec, now: datetime | None = None):
    df = loader.load_ohlcv(spec.asset, spec.start_date, spec.end_date, data_provider=spec.data_provider)
    currency = currency_of(df, spec)
    df = completed_bars(df, currency, now)
    if df.empty:
        raise ValueError(f"No completed trading days for {spec.asset}")
    return df, currency


def simulate_trader(spec: StrategySpec, deployed_on: date, now: datetime | None = None) -> dict:
    df, currency = load_completed(spec, now)
    first = int(np.searchsorted(df.index.values, np.datetime64(deployed_on), side="right"))
    runner = BacktestRunner(spec, df, trade_from=first, close_at_end=False)
    equity, dates, trades = runner.run()

    position = runner.portfolio.positions.get(spec.asset)
    price = float(df["Close"].iloc[-1])
    return {
        "currency": currency,
        "as_of": str(df.index[-1].date()),
        "last_price": round(price, 2),
        "equity": equity[-1] if equity else spec.initial_capital,
        "cash": round(runner.portfolio.cash, 2),
        "position_qty": round(position.quantity, 4) if position else 0.0,
        "avg_cost": round(position.avg_cost, 2) if position and position.quantity else None,
        "dates": dates, "equity_curve": equity, "trades": trades,
    }


def simulate_expert(spec: StrategySpec, deployed_on: date, now: datetime | None = None) -> dict:
    """Follow the expert's curve from the deployment date, rebased to the starting capital."""
    df, currency = load_completed(spec, now)
    result = EXPERTS[spec.strategy_type]().run(spec)
    if result.error:
        raise ValueError(result.error)

    last_final, start = str(df.index[-1].date()), deployed_on.isoformat()
    points = [(d, v) for d, v in zip(result.dates, result.equity_curve) if d <= last_final]
    before = [v for d, v in points if d <= start]
    base = before[-1] if before else points[0][1]
    scale = spec.initial_capital / base
    live = [(d, round(v * scale, 2)) for d, v in points if d > start]
    return {
        "currency": currency,
        "as_of": last_final,
        "last_price": round(float(df["Close"].iloc[-1]), 2),
        "equity": live[-1][1] if live else spec.initial_capital,
        "cash": None, "position_qty": None, "avg_cost": None,
        "dates": [d for d, _ in live], "equity_curve": [v for _, v in live],
        "trades": [{**t, "quantity": round(t["quantity"] * scale, 4)}
                   for t in result.trade_log if start < t["date"] <= last_final],
    }
