"""Each expert end to end on synthetic prices."""
import numpy as np
import pytest

from app.agents.expert import EXPERTS
from app.agents.expert.base import simulate_exposure
from app.agents.expert.microstructure import _bull_days
from app.data import loader
from app.nlp.schema import StrategySpec, StrategyType


def spec(expert, **kw):
    return StrategySpec(raw_prompt="", start_date="2022-01-03", end_date="2023-06-30", strategy_type=expert,
                        **{"asset": "AAPL", "data_provider": "yfinance", "monte_carlo_paths": 200, **kw})


@pytest.mark.parametrize("provider", ["yfinance", "angelone"])
@pytest.mark.parametrize("expert", list(StrategyType))
def test_expert_produces_a_valid_result(fake_market, expert, provider):
    result = EXPERTS[expert]().run(spec(expert, data_provider=provider))
    assert result.error is None
    assert len(result.equity_curve) == len(result.dates) > 300
    assert np.all(np.isfinite(result.equity_curve)) and min(result.equity_curve) > 0
    assert result.equity_curve[0] == pytest.approx(100_000, rel=0.01)


@pytest.mark.parametrize("asset", ["SPY", "NIFTY50"])
def test_alpha_expert_never_pairs_an_asset_with_itself(fake_market, asset):
    provider = "yfinance" if asset == "SPY" else "angelone"
    result = EXPERTS[StrategyType.ALPHA_SIGNAL]().run(spec(StrategyType.ALPHA_SIGNAL, asset=asset, data_provider=provider))
    assert result.error is None and result.metrics["paired_with"] != asset


@pytest.mark.parametrize("expert", [
    StrategyType.RISK_ANALYSIS, StrategyType.ALPHA_SIGNAL, StrategyType.PORTFOLIO,
    StrategyType.MICROSTRUCTURE, StrategyType.TREND_FOLLOWING, StrategyType.DERIVATIVES,
])
def test_expert_does_not_use_future_prices(monkeypatch, fake_market, expert):
    """Changing the last 60 days must not change the curve before them."""
    full = EXPERTS[expert]().run(spec(expert))

    def altered(*args, **kwargs):
        df = fake_market(*args, **kwargs)
        df.iloc[-60:] *= np.linspace(1, 3, 60)[:, None]
        return df

    monkeypatch.setattr(loader, "load_ohlcv", altered)
    changed = EXPERTS[expert]().run(spec(expert))
    assert changed.equity_curve[:-60] == pytest.approx(full.equity_curve[:-60])


def test_monte_carlo_bands_are_ordered_and_use_requested_paths(fake_market):
    result = EXPERTS[StrategyType.RISK_ANALYSIS]().run(spec(StrategyType.RISK_ANALYSIS, monte_carlo_paths=321))
    p5, p50, p95 = result.paths
    assert len(p5) == len(result.dates)
    assert p5[-1] < p50[-1] < p95[-1]
    assert result.metrics["monte_carlo_paths"] == 321


def test_microstructure_holds_bull_regimes_not_bear():
    """Regression: the state labels were read the wrong way round."""
    rng = np.random.default_rng(0)
    calm_up = rng.normal(0.004, 0.004, 80)
    crash = rng.normal(-0.02, 0.03, 30)
    returns = np.concatenate([calm_up, crash])
    bull = _bull_days(returns, len(returns) + 1)
    assert bull[61:80].mean() > 0.3
    assert bull[95:].mean() < 0.3


def test_exposure_simulation_accounting():
    s = StrategySpec(raw_prompt="", commission_pct=0.001, slippage_pct=0.0)
    curve, trades = simulate_exposure(np.array([100.0, 110.0, 99.0, 99.0]), list("abcd"), np.array([1, -1, 0, 0]), s)
    assert curve[1] == pytest.approx(100_000 * 0.999 * 1.1 * 0.998, abs=0.02)
    assert curve[2] == pytest.approx(curve[1] * 1.1 * 0.999, abs=0.02)
    assert [t["side"] for t in trades] == ["BUY", "SELL", "SHORT", "COVER"]
    assert [t["pnl_pct"] for t in trades] == [None, 10.0, None, 10.0]
