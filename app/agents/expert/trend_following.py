"""Trend Following Expert Agent: long while the 20-day SMA is above the 50-day SMA."""
from app.agents.expert.base import BaseExpertAgent, simulate_exposure
from app.nlp.schema import AgentResult, StrategySpec
from app.signals import sma


class TrendFollowingAgent(BaseExpertAgent):
    name = "Trend Following"

    def _simulate(self, spec: StrategySpec) -> AgentResult:
        df = self._load(spec.asset, spec)
        dates = self._dates(df)
        exposure = (sma(df["Close"], 20) > sma(df["Close"], 50)).astype(float).to_numpy()
        equity, trades = simulate_exposure(df["Close"].to_numpy(), dates, exposure, spec)
        return AgentResult(
            agent_name=self.name, equity_curve=equity, dates=dates, trade_log=trades,
            metrics={"time_in_market": round(float(exposure.mean()), 4)},
        )
