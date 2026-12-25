"""Assembles a Tearsheet from the trader's and the expert's results."""
from __future__ import annotations

import pandas as pd

from app.nlp.schema import AgentResult, StrategySpec, Tearsheet, TearsheetMetrics
from app.tearsheet.metrics import compute_metrics
from app.utils.dates import years_between
from app.utils.logger import get_logger

log = get_logger(__name__)


def align_curve(equity: list[float], dates: list[str], ref_dates: list[str]) -> list[float]:
    """Carry an equity curve onto ref_dates (last known value; first value before its start)."""
    if not equity or not dates:
        return []
    series = pd.Series(equity, index=pd.to_datetime(dates))
    series = series[~series.index.duplicated(keep="last")].sort_index()
    target = pd.to_datetime(ref_dates)
    merged = series.reindex(series.index.union(target.unique())).ffill().bfill()
    return [round(float(v), 2) for v in merged.reindex(target)]


def build_tearsheet(
    trader: AgentResult,
    expert: AgentResult,
    spec: StrategySpec,
    run_id: str,
    benchmark_equity: list[float] | None = None,
    benchmark_name: str = "SPY",
) -> Tearsheet:
    """`benchmark_equity` must already be aligned to the trader's dates."""
    ref_dates = trader.dates
    # Data can start later than requested (e.g. a recent listing), so annualise
    # over the period that was actually simulated.
    years = years_between(min(ref_dates), max(ref_dates)) if ref_dates else 0.0

    expert_equity = align_curve(expert.equity_curve, expert.dates, ref_dates)
    benchmark_equity = benchmark_equity or []

    trader_m = compute_metrics(trader.equity_curve, trader.trade_log, years)
    expert_m = compute_metrics(expert_equity, expert.trade_log, years)
    log.info(f"[Tearsheet] {run_id}: trader Sharpe={trader_m.sharpe}, expert Sharpe={expert_m.sharpe}")

    paths = [align_curve(p, expert.dates, ref_dates) for p in expert.paths]
    return Tearsheet(
        run_id=run_id,
        strategy_spec=spec,
        trader=trader,
        expert=expert.model_copy(update={"equity_curve": expert_equity, "dates": ref_dates, "paths": paths}),
        trader_metrics=trader_m,
        expert_metrics=expert_m,
        benchmark_equity=benchmark_equity,
        benchmark_metrics=compute_metrics(benchmark_equity, [], years) if benchmark_equity else TearsheetMetrics(),
        benchmark_name=benchmark_name,
        currency=trader.currency or "USD",
        expert_type=expert.agent_name,
    )
