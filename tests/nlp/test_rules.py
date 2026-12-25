"""Rule-based parsing: every documented example prompt, and honest failure."""
import json

import pytest

from app.nlp import parser as parser_module
from app.nlp.parser import StrategyParser


def rules(prompt):
    return StrategyParser().parse(prompt).parsed_rules_text.splitlines()


@pytest.mark.parametrize("prompt, expected", [
    ("Buy AAPL when the 20-day SMA crosses above the 50-day SMA and RSI(14) < 60.\n"
     "Sell when price closes below the 20-day SMA or RSI > 70.",
     ["ENTRY: SMA(20) crosses above SMA(50) AND RSI(14) < 60", "EXIT: PRICE < SMA(20) OR RSI(14) > 70"]),
    ("Buy RELIANCE when MACD histogram turns positive, sell when it turns negative.",
     ["ENTRY: MACD crosses above 0", "EXIT: MACD crosses below 0"]),
    ("Go long INFY when Bollinger Band width contracts below 2%.\nExit on 3% trailing stop.",
     ["ENTRY: BOLLINGER_WIDTH < 0.02", "EXIT: Trailing stop 3.0% below the peak"]),
    ("When RSI is oversold buy TSLA, when RSI is overbought sell. Stop loss 5%, take profit 12.5%",
     ["ENTRY: RSI(14) < 30", "EXIT: RSI(14) > 70", "EXIT: Stop loss at -5.0%", "EXIT: Take profit at +12.5%"]),
    ("Buy AAPL on a golden cross and sell on a death cross",
     ["ENTRY: SMA(50) crosses above SMA(200)", "EXIT: SMA(50) crosses below SMA(200)"]),
    ("50/200 EMA crossover on QQQ with 2% stop-loss",
     ["ENTRY: EMA(50) crosses above EMA(200)", "EXIT: Stop loss at -2.0%"]),
    ("Buy MSFT when price touches the lower Bollinger band; exit when price reaches the upper band",
     ["ENTRY: PRICE <= BOLLINGER_LOWER", "EXIT: PRICE >= BOLLINGER_UPPER"]),
    ("buy when stochastic is below 20, exit when RSI > 75 and price below 10-day EMA",
     ["ENTRY: STOCHASTIC < 20", "EXIT: RSI(14) > 75 AND PRICE < EMA(10)"]),
])
def test_prompt_becomes_rules(prompt, expected):
    assert rules(prompt) == expected


def test_settings_are_read_from_prompt():
    spec = StrategyParser().parse(
        "Buy RELIANCE when RSI < 30. Capital ₹10,00,000. Commission 10 bps, slippage 0.1%. "
        "Date range 2022-01-01 to 2023-06-30.")
    assert (spec.asset, spec.start_date, spec.end_date) == ("RELIANCE", "2022-01-01", "2023-06-30")
    assert spec.initial_capital == 1_000_000
    assert spec.commission_pct == pytest.approx(0.001) and spec.slippage_pct == pytest.approx(0.001)
    assert spec.warnings == []


def test_locked_fields_win_over_prompt():
    spec = StrategyParser().parse("Buy AAPL when RSI < 30", asset="MSFT", locked_fields={"asset"})
    assert spec.asset == "MSFT" and spec.extracted_fields == []


def test_unknown_rule_is_reported_not_replaced():
    spec = StrategyParser().parse("Buy TSLA when the moon is full")
    assert spec.entry_conditions == []
    assert any("No entry rule" in w for w in spec.warnings)


def test_ignored_number_is_reported():
    spec = StrategyParser().parse("Buy AAPL when price is 5% below the 20 SMA")
    assert any("5%" in w for w in spec.warnings)


@pytest.mark.parametrize("prompt", ["Go short TSLA when RSI > 80", "Pairs trade: go long MSFT, short GOOGL"])
def test_unsupported_strategies_are_refused(prompt):
    with pytest.raises(ValueError, match="long-only"):
        StrategyParser().parse(prompt)


@pytest.mark.parametrize("prompt, expert", [
    ("Buy when RSI < 30 using a variance-free moderate generated signal", "alpha_signal"),   # not var/rate
    ("Compute a delta hedge for call options", "derivatives"),
    ("Hold treasury bonds", "fixed_income"),
])
def test_expert_classification_matches_whole_words(prompt, expert):
    assert StrategyParser().parse(prompt).strategy_type.value == expert


# ── LLM path ────────────────────────────────────────────────────────────────

@pytest.fixture
def llm(monkeypatch):
    def install(reply):
        monkeypatch.setattr(parser_module, "llm_available", lambda key=None: True)
        monkeypatch.setattr(parser_module, "complete", lambda *a, **k: reply)
    return install


def test_llm_reply_is_validated(llm):
    llm("```json\n" + json.dumps({
        "asset": "AAPL", "exit_logic": "any", "confidence": 0.9,
        "entry_conditions": [
            {"indicator": "rsi", "params": {"period": 14.0}, "operator": "<", "value": 30},
            {"indicator": "ASTROLOGY", "params": {}, "operator": ">", "value": 1},
            {"indicator": "SMA", "params": {"window": -5}, "operator": ">", "value": 1}],
        "exit_conditions": [{"indicator": "TRAILING_STOP", "params": {}, "operator": ">=", "value": 0.03}],
    }) + "\n```")
    spec = StrategyParser().parse("Buy Apple when it is oversold")
    assert spec.asset == "AAPL"
    assert spec.parsed_rules_text.splitlines() == ["ENTRY: RSI(14) < 30", "EXIT: Trailing stop 3.0% below the peak"]
    assert len(spec.warnings) == 2


@pytest.mark.parametrize("reply", ["", "Sorry, I can't", '{"entry_conditions": "RSI"}'])
def test_bad_llm_reply_falls_back_to_rules(llm, reply):
    llm(reply)
    assert StrategyParser().parse("Buy when RSI < 30").parsed_rules_text.startswith("ENTRY: RSI(14) < 30")
