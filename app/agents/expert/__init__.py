"""Expert agents: domain-specific benchmarks for the trader's strategy."""
from app.agents.expert.alpha_signal import AlphaSignalAgent
from app.agents.expert.base import BaseExpertAgent
from app.agents.expert.derivatives_pricing import DerivativesPricingAgent
from app.agents.expert.fixed_income import FixedIncomeAgent
from app.agents.expert.microstructure import MicrostructureAgent
from app.agents.expert.portfolio_construction import PortfolioAgent
from app.agents.expert.risk_analysis import RiskAnalysisAgent
from app.agents.expert.trend_following import TrendFollowingAgent
from app.nlp.schema import StrategyType

EXPERTS: dict[StrategyType, type[BaseExpertAgent]] = {
    StrategyType.RISK_ANALYSIS: RiskAnalysisAgent,
    StrategyType.ALPHA_SIGNAL: AlphaSignalAgent,
    StrategyType.PORTFOLIO: PortfolioAgent,
    StrategyType.DERIVATIVES: DerivativesPricingAgent,
    StrategyType.FIXED_INCOME: FixedIncomeAgent,
    StrategyType.MICROSTRUCTURE: MicrostructureAgent,
    StrategyType.TREND_FOLLOWING: TrendFollowingAgent,
}
