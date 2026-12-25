"""The engine must trade exactly when the rules say so."""
import numpy as np
import pytest

from app.engine.indicators import SUPPORTED_INDICATORS, SignalEvaluator
from app.engine.runner import BacktestRunner
from app.nlp.schema import StrategySpec, TradeCondition
from tests.conftest import make_prices


def cond(indicator, operator, value, **params):
    return TradeCondition(indicator=indicator, operator=operator, value=value, params=params)


def run(closes, entry=(), exits=(), **kw):
    options = {k: kw.pop(k) for k in ("trade_from", "close_at_end") if k in kw}
    spec = StrategySpec(raw_prompt="", asset="T", entry_conditions=list(entry), exit_conditions=list(exits), **kw)
    runner = BacktestRunner(spec, make_prices(closes), **options)
    return *runner.run(), runner


def test_stop_loss_fires_without_the_other_exit():
    """Regression: exits used to be ANDed, so a stop next to an RSI rule never fired."""
    _, _, trades, _ = run([100, 101, 90, 80, 70], exits=[cond("RSI", ">", 70), cond("POSITION_PNL", "<", -0.05)])
    assert [t["side"] for t in trades] == ["BUY", "SELL"]
    assert trades[1]["reason"] == "stop_loss" and trades[1]["price"] == pytest.approx(89.96, abs=0.01)


def test_trailing_stop_measures_from_the_peak():
    _, dates, trades, _ = run([100, 120, 118, 115, 130], exits=[cond("TRAILING_STOP", ">=", 0.04)])
    assert trades[1]["reason"] == "trailing_stop" and trades[1]["date"] == dates[3]


def test_exit_logic_all_versus_any():
    exits = [cond("PRICE", ">", 105), cond("PRICE", ">", 115)]
    prices = [100, 110, 120, 90]
    assert run(prices, exits=exits, exit_logic="any")[2][1]["price"] < 111
    assert run(prices, exits=exits, exit_logic="all")[2][1]["price"] > 115


def test_costs_never_make_cash_negative_and_are_charged():
    equity, _, trades, runner = run([100, 100], commission_pct=0.01, slippage_pct=0.01)
    assert runner.portfolio.cash >= 0
    assert equity[-1] == pytest.approx(100_000 * 0.99 * 0.99 / (1.01 * 1.01), rel=1e-6)
    assert trades[1]["quantity"] > 0          # regression: logged as 0


def test_max_position_limits_the_stake():
    _, _, _, runner = run([100, 100], max_position_pct=0.25, close_at_end=False)
    assert runner.portfolio.cash == pytest.approx(75_000)


def test_trade_from_only_warms_up_before_it():
    equity, dates, trades, _ = run([1, 2, 3, 100, 110], trade_from=3, close_at_end=False)
    assert len(equity) == len(dates) == 2 and trades[0]["date"] == dates[0] and len(trades) == 1


@pytest.mark.parametrize("name", sorted(SUPPORTED_INDICATORS))
def test_every_supported_indicator_is_really_computed(name):
    """Regression: unknown indicators silently used the price instead."""
    rng = np.random.default_rng(1)
    df = make_prices(100 * np.cumprod(1 + rng.normal(0, 0.02, 120)))
    from app.engine.indicators import _series
    values = _series(df, name, {})
    assert np.isfinite(values[-1])
    if name != "PRICE":
        assert not np.allclose(values[-20:], df["Close"].to_numpy()[-20:])


def test_unsupported_indicator_raises():
    with pytest.raises(ValueError, match="Unsupported"):
        SignalEvaluator(StrategySpec(raw_prompt="", entry_conditions=[cond("MAGIC", ">", 1)]), make_prices([1, 2]))
