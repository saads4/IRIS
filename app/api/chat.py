"""POST /chat — the IRIS assistant: an LLM when configured, otherwise built-in answers."""
from __future__ import annotations

from typing import List, Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.llm import complete

router = APIRouter()


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class StrategyContext(BaseModel):
    prompt: Optional[str] = None
    asset: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    capital: Optional[float] = None
    currency: Optional[str] = None
    rules: Optional[str] = None
    expert_type: Optional[str] = None
    trader_sharpe: Optional[float] = None
    trader_cagr: Optional[float] = None
    trader_max_dd: Optional[float] = None
    trade_count: Optional[int] = None
    expert_sharpe: Optional[float] = None
    benchmark_name: Optional[str] = None
    benchmark_sharpe: Optional[float] = None
    narrative: Optional[str] = None

    @property
    def has_results(self) -> bool:
        return self.trader_sharpe is not None

    def results_line(self) -> str:
        return (f"Sharpe {self.trader_sharpe:.2f}, CAGR {(self.trader_cagr or 0):.1%}, "
                f"max drawdown {(self.trader_max_dd or 0):.1%}, {self.trade_count or 0} closed trades")


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(min_length=1, max_length=50)
    strategy_context: Optional[StrategyContext] = None


class ChatResponse(BaseModel):
    message: str


def _system_prompt(ctx: Optional[StrategyContext]) -> str:
    parts = [
        "You are IRIS AI, an expert quantitative trading assistant embedded in the IRIS backtesting platform.",
        "You help users understand their trading strategies, interpret performance metrics, and suggest improvements.",
        "Be concise, precise, and use financial terminology appropriately. Keep responses under 300 words.",
        "Only quote figures given below; if there are none, say the user should run a backtest first.",
    ]
    if ctx:
        if ctx.prompt:
            parts.append(f'Current strategy: "{ctx.prompt}"')
        if ctx.rules:
            parts.append(f"Rules as executed:\n{ctx.rules}")
        if ctx.asset:
            parts.append(f"Asset: {ctx.asset}, period: {ctx.start_date} to {ctx.end_date}")
        if ctx.capital:
            parts.append(f"Initial capital: {ctx.capital:,.0f} {ctx.currency or ''}")
        if ctx.has_results:
            parts.append(f"Backtest results: {ctx.results_line()}")
            if ctx.expert_sharpe is not None:
                parts.append(f"{ctx.expert_type} expert Sharpe: {ctx.expert_sharpe:.2f}")
            if ctx.benchmark_sharpe is not None:
                parts.append(f"{ctx.benchmark_name} Sharpe: {ctx.benchmark_sharpe:.2f}")
        if ctx.narrative:
            parts.append(f"IRIS narrative: {ctx.narrative}")
    return "\n".join(parts)


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.messages[-10:]]
    reply = complete(_system_prompt(req.strategy_context), history, max_tokens=500, temperature=0.5)
    return ChatResponse(message=reply or _builtin_answer(req.messages[-1].content, req.strategy_context))


_GLOSSARY = [
    (("sortino",), "Sortino Ratio is like Sharpe but only penalises downside volatility, so upward swings don't count against you."),
    (("sharpe",), "Sharpe Ratio = (return − risk-free rate) ÷ volatility. IRIS assumes a 4% risk-free rate. Above 1.0 is good, above 2.0 is excellent."),
    (("calmar",), "Calmar Ratio = CAGR ÷ max drawdown: how much annual return you earned per unit of worst-case loss."),
    (("drawdown", "risk"), "Max Drawdown is the worst peak-to-trough loss. Closer to zero is better. Read it with Sharpe for a full risk picture."),
    (("cagr",), "CAGR is the annualised compound growth rate of the portfolio over the backtest period."),
    (("win rate",), "Win Rate is the share of closed trades that made money. A low win rate can still be profitable if winners are larger than losers."),
    (("improve", "optimi", "better"), "Things to try: longer or shorter indicator periods, a stop loss or trailing stop, a second entry filter such as RSI, and testing the same rules on other assets and periods to check they aren't overfitted."),
    (("automate", "deploy", "paper"), "Automate starts a paper-trading deployment: a local simulation that follows your rules on each new daily close, or orders on your Alpaca paper account if its keys are configured. No real money is used."),
    (("angel", "yfinance", "nse", "data"), "Use the switch in the top bar: Angel One covers NSE/BSE and needs credentials in .env; YFinance covers global markets without any."),
    (("help", "what can you"), "Ask me about your backtest results, a metric (Sharpe, Sortino, Calmar, CAGR, drawdown, win rate), ways to improve a strategy, or how automation works."),
]


def _builtin_answer(question: str, ctx: Optional[StrategyContext]) -> str:
    """Keyword answers for when no LLM is configured or reachable."""
    q = question.lower()
    if ctx and ctx.has_results and any(w in q for w in ("perform", "result", "how did", "how is", "summar")):
        return f"{ctx.asset}: {ctx.results_line()}.\n\n{ctx.narrative or ''}".strip()
    for words, answer in _GLOSSARY:
        if any(w in q for w in words):
            return answer
    return ("I'm running without a language model, so I can only answer questions about metrics, your latest "
            "results and how IRIS works. Set GROQ_API_KEY, ANTHROPIC_API_KEY or OPENROUTER_API_KEY in .env "
            "for full answers.")
