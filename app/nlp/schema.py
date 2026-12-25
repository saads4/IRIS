"""Pydantic models shared by the parser, agents, engine and API."""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator, model_validator

DataProvider = Literal["angelone", "yfinance"]
Logic = Literal["all", "any"]
MetricValue = Union[bool, int, float, str, None]

ASSET_PATTERN = r"^[A-Z0-9^][A-Z0-9.&\-=^]{0,24}$"


class StrategyType(str, Enum):
    RISK_ANALYSIS = "risk_analysis"
    DERIVATIVES = "derivatives"
    PORTFOLIO = "portfolio"
    ALPHA_SIGNAL = "alpha_signal"
    FIXED_INCOME = "fixed_income"
    MICROSTRUCTURE = "microstructure"
    TREND_FOLLOWING = "trend_following"


class TradeCondition(BaseModel):
    indicator: str        # e.g. "SMA", "RSI", "MACD"
    params: Dict[str, Any] = {}
    operator: str         # e.g. "crosses_above", ">", "<", "crosses_below"
    value: Any            # threshold or another indicator


class StrategySpec(BaseModel):
    raw_prompt: str
    asset: str = "SPY"
    start_date: str = "2019-01-01"
    end_date: str = "2024-12-31"
    initial_capital: float = 100_000.0
    commission_pct: float = 0.001
    slippage_pct: float = 0.0005
    max_position_pct: float = 1.0
    monte_carlo_paths: int = 1000
    entry_conditions: List[TradeCondition] = []
    exit_conditions: List[TradeCondition] = []
    entry_logic: Logic = "all"
    # Applies to indicator exits. Stops and profit targets always exit on their own.
    exit_logic: Logic = "any"
    strategy_type: StrategyType = StrategyType.ALPHA_SIGNAL
    confidence: float = 0.0
    parsed_rules_text: str = ""
    warnings: List[str] = []            # parts of the prompt that were not applied
    extracted_fields: List[str] = []    # settings that were read from the prompt
    data_provider: DataProvider = "angelone"


class AgentResult(BaseModel):
    agent_name: str
    equity_curve: List[float] = []
    dates: List[str] = []
    trade_log: List[Dict[str, Any]] = []
    metrics: Dict[str, MetricValue] = {}
    paths: List[List[float]] = []       # Monte Carlo percentile bands (p5, p50, p95)
    currency: Optional[str] = None
    error: Optional[str] = None
    elapsed_seconds: float = 0.0


class VerifierResult(BaseModel):
    ok: bool
    issues: List[str] = []
    agent_to_retry: Optional[str] = None


class TearsheetMetrics(BaseModel):
    sharpe: float = 0.0
    sortino: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    cagr: float = 0.0
    calmar: float = 0.0
    total_return: float = 0.0
    volatility: float = 0.0
    trade_count: int = 0


class Tearsheet(BaseModel):
    run_id: str
    strategy_spec: StrategySpec
    trader: AgentResult
    expert: AgentResult
    trader_metrics: TearsheetMetrics = TearsheetMetrics()
    expert_metrics: TearsheetMetrics = TearsheetMetrics()
    # Empty when the benchmark could not be loaded
    benchmark_equity: List[float] = []
    benchmark_metrics: TearsheetMetrics = TearsheetMetrics()
    benchmark_name: str = "SPY"
    currency: str = "USD"
    narrative: str = ""
    expert_type: str = ""
    # Why the expert cannot be automated, or None if it can
    expert_automation_blocker: Optional[str] = None


class RunRequest(BaseModel):
    """
    Fields sent explicitly win over anything written in the prompt; omitted
    fields are read from the prompt, then fall back to these defaults.
    """
    prompt: str = Field(min_length=3, max_length=5000)
    asset: str = Field("SPY", pattern=ASSET_PATTERN)
    start_date: str = "2019-01-01"
    end_date: str = "2024-12-31"
    initial_capital: float = Field(100_000.0, ge=1_000, le=1e9)
    commission_bps: float = Field(10.0, ge=0, le=1_000)
    slippage_bps: float = Field(5.0, ge=0, le=1_000)
    max_position_pct: float = Field(1.0, gt=0, le=1)
    monte_carlo_paths: int = Field(1000, ge=100, le=50_000)
    expert_type: Optional[StrategyType] = None
    groq_api_key: Optional[str] = None
    data_provider: DataProvider = "angelone"

    @field_validator("asset", mode="before")
    @classmethod
    def _normalise_asset(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("start_date", "end_date")
    @classmethod
    def _iso_date(cls, value: str) -> str:
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            raise ValueError("must be a real date in YYYY-MM-DD format")

    @model_validator(mode="after")
    def _date_order(self):
        if self.start_date >= self.end_date:
            raise ValueError("start_date must be before end_date")
        if self.start_date >= date.today().isoformat():
            raise ValueError("start_date must be in the past")
        return self
