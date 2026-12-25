"""Paper trading: the local simulation and the (mocked) Alpaca paper account."""
import json
from datetime import datetime, timezone

import httpx
import pandas as pd
import pytest
from sqlmodel import Session, SQLModel, create_engine

from app.automation import alpaca, service
from app.automation.market_clock import completed_bars
from app.data import loader
from app.models import BrokerOrder, Deployment
from app.nlp.schema import StrategySpec, TradeCondition
from tests.conftest import make_prices

DEPLOYED = datetime(2024, 3, 1, 12)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


@pytest.fixture
def prices(monkeypatch):
    """prices(closes): last bars of an otherwise flat series ending `closes`; first of them is 2024-03-04."""
    state = {}

    def set_closes(*closes):
        before = pd.date_range(end="2024-03-01", periods=30, freq="B")
        df = make_prices([100.0] * 30 + list(closes))
        df.index = before.append(pd.date_range("2024-03-04", periods=len(closes), freq="B"))
        df.attrs["currency"] = "USD"
        state["df"] = df
        # Evening of the last bar's day, after the US close
        return (df.index[-1] + pd.Timedelta(hours=23)).to_pydatetime().replace(tzinfo=timezone.utc)

    monkeypatch.setattr(loader, "load_ohlcv", lambda *a, **k: state["df"])
    return set_closes


def make_spec(**kw):
    return StrategySpec(**{
        "raw_prompt": "", "asset": "AAPL", "data_provider": "yfinance", "commission_pct": 0, "slippage_pct": 0,
        "initial_capital": 10_000,
        "entry_conditions": [TradeCondition(indicator="PRICE", operator=">", value=105)],
        "exit_conditions": [TradeCondition(indicator="POSITION_PNL", operator="<", value=-0.05)], **kw})


def deployed(session, spec, **kw):
    d = service.deploy(session, spec, **kw)
    d.created_at = DEPLOYED
    session.add(d)
    session.commit()
    return d


# ── Local simulation ────────────────────────────────────────────────────────

def test_simulation_starts_in_cash_and_trades_only_after_deployment(session, prices):
    d = deployed(session, make_spec())
    now = prices()
    d = service.sync(session, d, now=now)
    assert d.last_error is None and d.snapshot["equity"] == 10_000 and d.snapshot["trades"] == []

    d = service.sync(session, d, now=prices(100, 110, 121))
    assert [t["date"] for t in d.snapshot["trades"]] == ["2024-03-05"]
    assert d.snapshot["equity"] == pytest.approx(11_000)

    d = service.sync(session, d, now=prices(100, 110, 121, 90))
    assert [t["reason"] for t in d.snapshot["trades"]] == ["signal", "stop_loss"]
    assert d.snapshot["position_qty"] == 0


def test_simulation_sync_is_idempotent(session, prices):
    d = deployed(session, make_spec())
    now = prices(110, 121)
    first = dict(service.sync(session, d, now=now).snapshot)
    assert service.sync(session, d, now=now).snapshot == first


def test_stopped_deployment_is_frozen(session, prices):
    d = deployed(session, make_spec())
    service.stop(session, d)
    assert service.sync(session, d, now=prices(110, 121)).last_synced_at is None


def test_sync_records_provider_failure(session, prices, monkeypatch):
    d = deployed(session, make_spec())

    def fail(*a, **k):
        raise ValueError("provider down")

    monkeypatch.setattr(loader, "load_ohlcv", fail)
    d = service.sync(session, d)
    assert d.last_error == "provider down" and d.status == "active"


def test_expert_deployment_follows_expert_from_deployment_date(session, fake_market):
    d = deployed(session, make_spec(strategy_type="trend_following"), use_expert=True)
    d = service.sync(session, d, now=datetime(2024, 4, 1, 23, tzinfo=timezone.utc))
    assert d.last_error is None
    assert min(d.snapshot["dates"]) == "2024-03-04"
    assert d.snapshot["equity_curve"][0] == pytest.approx(10_000, rel=0.06)


@pytest.mark.parametrize("expert", ["fixed_income", "derivatives"])
def test_model_only_experts_cannot_be_automated(session, expert):
    with pytest.raises(ValueError, match="expert"):
        service.deploy(session, make_spec(strategy_type=expert), use_expert=True)


def test_unfinished_bar_is_ignored():
    df = make_prices([1, 2], start="2024-03-04")
    during = datetime(2024, 3, 5, 18, tzinfo=timezone.utc)
    after = datetime(2024, 3, 5, 22, tzinfo=timezone.utc)
    assert len(completed_bars(df, "USD", during)) == 1
    assert len(completed_bars(df, "USD", after)) == 2


# ── Alpaca paper account ────────────────────────────────────────────────────

class FakeAlpaca:
    """Enough of the Alpaca REST API to exercise the client."""

    def __init__(self):
        self.orders, self.fill_price, self.reject = {}, None, False
        self.tradable = True

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert request.url.host == "paper-api.alpaca.markets"
        assert request.headers["APCA-API-KEY-ID"] == "key"
        path = request.url.path.removeprefix("/v2")
        if path == "/account":
            return httpx.Response(200, json={"trading_blocked": False})
        if path.startswith("/assets/"):
            return httpx.Response(200, json={"tradable": self.tradable})
        if path == "/orders:by_client_order_id":
            order = self.orders.get(request.url.params["client_order_id"])
            if not order:
                return httpx.Response(404, json={"message": "not found"})
            if self.fill_price and order["status"] == "accepted":
                order |= {"status": "filled", "filled_qty": order["qty"], "filled_avg_price": str(self.fill_price),
                          "filled_at": "2024-03-06T14:30:00Z"}
            return httpx.Response(200, json=order)
        if request.method == "DELETE":
            next(o for o in self.orders.values() if o["id"] == path.split("/")[-1])["status"] = "canceled"
            return httpx.Response(204)
        body = json.loads(request.content)
        if self.reject:
            return httpx.Response(403, json={"message": "insufficient buying power"})
        assert body["client_order_id"] not in self.orders, "duplicate order"
        self.orders[body["client_order_id"]] = {**body, "id": f"o{len(self.orders)}", "status": "accepted", "filled_qty": "0"}
        return httpx.Response(200, json=self.orders[body["client_order_id"]])


@pytest.fixture
def broker(monkeypatch):
    monkeypatch.setattr(alpaca.settings, "alpaca_api_key", "key")
    monkeypatch.setattr(alpaca.settings, "alpaca_secret_key", "secret")
    fake = FakeAlpaca()
    real = alpaca.AlpacaPaperClient
    monkeypatch.setattr(alpaca, "AlpacaPaperClient", lambda: real(transport=httpx.MockTransport(fake.handle)))
    return fake


def test_broker_mode_needs_keys(session):
    with pytest.raises(ValueError, match="ALPACA_API_KEY"):
        service.deploy(session, make_spec(), mode="alpaca_paper")


@pytest.mark.parametrize("change", [{"data_provider": "angelone"}, {"asset": "RELIANCE.NS"}])
def test_broker_mode_refuses_non_us_assets(session, broker, change):
    with pytest.raises(ValueError, match="US stocks only"):
        service.deploy(session, make_spec(**change), mode="alpaca_paper")


def test_broker_round_trip(session, broker, prices):
    d = deployed(session, make_spec(), mode="alpaca_paper")
    now = prices(100, 110)
    d = service.sync(session, d, now=now)
    assert d.last_error is None
    [order] = broker.orders.values()
    assert (order["side"], order["qty"], order["symbol"]) == ("buy", "90", "AAPL")     # floor(10000 / 110)

    service.sync(session, d, now=now)                    # same day again, still open
    service.sync(session, d, now=prices(100, 110, 111))  # next day, still open
    assert len(broker.orders) == 1

    broker.fill_price = 112
    d = service.sync(session, d, now=prices(100, 110, 111, 120))
    assert d.snapshot["position_qty"] == 90
    assert d.snapshot["equity"] == pytest.approx(10_000 + 90 * (120 - 112))

    d = service.sync(session, d, now=prices(100, 110, 111, 120, 100))    # -10.7%: stop loss
    assert [o["side"] for o in broker.orders.values()] == ["buy", "sell"]
    d = service.sync(session, d, now=prices(100, 110, 111, 120, 100, 101))
    assert d.snapshot["position_qty"] == 0


def test_rejected_order_is_reported_and_retried(session, broker, prices):
    d = deployed(session, make_spec(), mode="alpaca_paper")
    broker.reject = True
    d = service.sync(session, d, now=prices(110))
    assert "insufficient buying power" in d.last_error and not broker.orders
    broker.reject = False
    d = service.sync(session, d, now=prices(110))
    assert d.last_error is None and len(broker.orders) == 1


def test_stop_cancels_open_orders(session, broker, prices):
    d = deployed(session, make_spec(), mode="alpaca_paper")
    service.sync(session, d, now=prices(110))
    service.stop(session, d)
    assert [o["status"] for o in broker.orders.values()] == ["canceled"]
    assert session.get(Deployment, d.id).status == "stopped"
    assert session.get(BrokerOrder, f"iris-{d.id}-2024-03-04-buy") is not None


def test_experts_run_in_simulation_only(session, broker):
    with pytest.raises(ValueError, match="local simulation only"):
        service.deploy(session, make_spec(strategy_type="trend_following"), use_expert=True, mode="alpaca_paper")
