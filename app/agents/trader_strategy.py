"""Trader Strategy Agent — runs the trader's exact rules through the backtest engine."""
from __future__ import annotations

import time

from app.data import loader
from app.engine.runner import BacktestRunner
from app.nlp.schema import AgentResult, StrategySpec
from app.utils.logger import get_logger

log = get_logger(__name__)


def currency_of(df, spec: StrategySpec) -> str:
    fallback = "INR" if spec.data_provider == "angelone" or spec.asset.endswith((".NS", ".BO")) else "USD"
    return df.attrs.get("currency") or fallback


class TraderStrategyAgent:
    name = "Trader Strategy"

    def run(self, spec: StrategySpec) -> AgentResult:
        t0 = time.time()
        try:
            df = loader.load_ohlcv(spec.asset, spec.start_date, spec.end_date, data_provider=spec.data_provider)
            runner = BacktestRunner(spec=spec, data=df)
            equity_curve, dates, trade_log = runner.run()
            result = AgentResult(
                agent_name=self.name,
                equity_curve=equity_curve,
                dates=dates,
                trade_log=trade_log,
                currency=currency_of(df, spec),
                metrics={
                    "total_commission": round(runner.portfolio.total_commission, 2),
                    "total_slippage": round(runner.portfolio.total_slippage, 2),
                },
            )
        except Exception as e:
            log.error(f"[{self.name}] {type(e).__name__}: {e}", exc_info=not isinstance(e, ValueError))
            result = AgentResult(agent_name=self.name, error=str(e))
        result.elapsed_seconds = round(time.time() - t0, 2)
        return result
