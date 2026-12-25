"""
Manager / Orchestrator Agent.

Parses the prompt, runs the trader and expert agents in parallel, has the
result verified and compared, and writes the narrative.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.agents.comparator import ComparatorAgent
from app.agents.expert import EXPERTS
from app.agents.trader_strategy import TraderStrategyAgent
from app.agents.verifier import VerifierAgent
from app.llm import complete
from app.nlp.parser import StrategyParser
from app.nlp.schema import RunRequest, StrategySpec, Tearsheet
from app.utils.logger import get_logger, new_run_id

log = get_logger(__name__)

_NARRATE_PROMPT = (
    Path(__file__).parent.parent / "nlp" / "prompts" / "narrate_tearsheet.txt"
).read_text(encoding="utf-8")


class ManagerAgent:

    def __init__(self):
        self.parser = StrategyParser()
        self.verifier = VerifierAgent()
        self.comparator = ComparatorAgent()

    def parse(self, req: RunRequest, *, prompt_wins: bool = False) -> StrategySpec:
        """
        prompt_wins=True (the auto-fill button) lets settings written in the
        prompt replace the submitted ones; otherwise explicit fields win.
        """
        spec = self.parser.parse(
            prompt=req.prompt,
            asset=req.asset,
            start_date=req.start_date,
            end_date=req.end_date,
            initial_capital=req.initial_capital,
            commission_pct=req.commission_bps / 10_000,
            slippage_pct=req.slippage_bps / 10_000,
            max_position_pct=req.max_position_pct,
            monte_carlo_paths=req.monte_carlo_paths,
            data_provider=req.data_provider,
            locked_fields=frozenset() if prompt_wins else req.model_fields_set,
            groq_api_key=req.groq_api_key,
        )
        if req.expert_type and not prompt_wins:
            spec.strategy_type = req.expert_type
        return spec

    def run(self, req: RunRequest) -> Tearsheet:
        run_id, t0 = new_run_id(), time.time()
        spec = self.parse(req)
        log.info(f"=== Run {run_id} | {spec.asset} | {spec.start_date} -> {spec.end_date} "
                 f"| {spec.strategy_type.value} | {spec.data_provider} ===")

        trader_agent, expert_agent = TraderStrategyAgent(), EXPERTS[spec.strategy_type]()
        with ThreadPoolExecutor(max_workers=2) as executor:
            trader_future = executor.submit(trader_agent.run, spec)
            expert_future = executor.submit(expert_agent.run, spec)
            trader, expert = trader_future.result(), expert_future.result()

        check = self.verifier.verify(trader, expert, spec)
        if not check.ok:
            # One retry covers transient data-provider failures.
            if check.agent_to_retry == trader.agent_name:
                trader = trader_agent.run(spec)
            elif check.agent_to_retry == expert.agent_name:
                expert = expert_agent.run(spec)
            check = self.verifier.verify(trader, expert, spec)
        if not check.ok:
            raise ValueError("; ".join(check.issues))

        tearsheet = self.comparator.compare(trader, expert, spec, run_id)
        tearsheet.expert_automation_blocker = expert_agent.automation_blocker
        tearsheet.narrative = self._narrate(tearsheet, req.groq_api_key)
        log.info(f"=== Run {run_id} complete in {time.time() - t0:.2f}s ===")
        return tearsheet

    def _narrate(self, ts: Tearsheet, groq_api_key: str | None = None) -> str:
        tm, em, bm = ts.trader_metrics, ts.expert_metrics, ts.benchmark_metrics
        bench = (f"{ts.benchmark_name} benchmark: CAGR={bm.cagr:.1%}, Sharpe={bm.sharpe:.2f}"
                 if ts.benchmark_equity else "Benchmark: unavailable")
        facts = (
            f"Trader: CAGR={tm.cagr:.1%}, Sharpe={tm.sharpe:.2f}, MaxDD={tm.max_drawdown:.1%}, "
            f"WinRate={tm.win_rate:.1%}, ClosedTrades={tm.trade_count}, TotalReturn={tm.total_return:.1%}\n"
            f"Expert ({ts.expert_type}): CAGR={em.cagr:.1%}, Sharpe={em.sharpe:.2f}, MaxDD={em.max_drawdown:.1%}\n"
            f"Expert can be automated: {'no, ' + ts.expert_automation_blocker if ts.expert_automation_blocker else 'yes'}\n"
            f"{bench}\nStrategy: {ts.strategy_spec.parsed_rules_text}"
        )
        return complete(_NARRATE_PROMPT, facts, groq_api_key=groq_api_key) or self._plain_summary(ts)

    @staticmethod
    def _plain_summary(ts: Tearsheet) -> str:
        tm, em, bm = ts.trader_metrics, ts.expert_metrics, ts.benchmark_metrics
        if tm.trade_count == 0:
            text = "Your rules never triggered a trade in this period, so the capital stayed in cash. "
        else:
            text = (f"Your strategy returned {tm.total_return:.1%} over {tm.trade_count} closed "
                    f"trade{'s' if tm.trade_count != 1 else ''} (CAGR {tm.cagr:.1%}, Sharpe {tm.sharpe:.2f}, "
                    f"max drawdown {tm.max_drawdown:.1%}). ")
        text += f"The {ts.expert_type} expert achieved CAGR {em.cagr:.1%} with Sharpe {em.sharpe:.2f}. "
        if ts.benchmark_equity:
            text += f"Holding {ts.benchmark_name} returned CAGR {bm.cagr:.1%} with Sharpe {bm.sharpe:.2f}. "

        candidates = {"trader": tm.sharpe} if tm.trade_count else {}
        if not ts.expert_automation_blocker:
            candidates["expert"] = em.sharpe
        best = max(candidates, key=candidates.get, default=None)
        if best is None or candidates[best] <= 0 or (ts.benchmark_equity and candidates[best] < bm.sharpe):
            return text + "Neither beats the alternatives on risk-adjusted return, so refine the rules before automating."
        if best == "trader":
            return text + "On risk-adjusted return your strategy comes out ahead; consider paper trading it."
        return text + "On risk-adjusted return the expert comes out ahead; consider paper trading it."
