"""Comparator Agent — adds the market benchmark and builds the tearsheet."""
from __future__ import annotations

from app.data import loader
from app.nlp.schema import AgentResult, StrategySpec, Tearsheet
from app.tearsheet.builder import align_curve, build_tearsheet
from app.utils.logger import get_logger

log = get_logger(__name__)


class ComparatorAgent:
    name = "Comparator"

    def compare(self, trader: AgentResult, expert: AgentResult, spec: StrategySpec, run_id: str) -> Tearsheet:
        ticker, benchmark_name = loader.market_defaults(spec.data_provider)["benchmark"]
        benchmark: list[float] = []
        try:
            df = loader.load_ohlcv(ticker, spec.start_date, spec.end_date, data_provider=spec.data_provider)
            closes = align_curve(df["Close"].tolist(), [str(d.date()) for d in df.index], trader.dates)
            benchmark = [round(spec.initial_capital * c / closes[0], 2) for c in closes]
        except ValueError as e:
            # The tearsheet says the benchmark is missing instead of drawing a fake one.
            log.warning(f"[{self.name}] No {benchmark_name} benchmark: {e}")
        return build_tearsheet(trader, expert, spec, run_id, benchmark, benchmark_name)
